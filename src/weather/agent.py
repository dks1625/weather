from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx2
from dotenv import load_dotenv
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from openai import AsyncOpenAI

from weather.config import Settings

log = logging.getLogger(__name__)


def _mcp_tools_to_openai(tools: list[Any]) -> list[dict[str, Any]]:
    converted = []
    for tool in tools:
        converted.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.input_schema,
                },
            }
        )
    return converted


def _tool_result_to_text(result: Any) -> str:
    if getattr(result, "isError", False):
        return "Tool error: " + "\n".join(
            getattr(item, "text", str(item)) for item in result.content
        )
    chunks = []
    for item in getattr(result, "content", []):
        text = getattr(item, "text", None)
        chunks.append(text if text is not None else str(item))
    return "\n".join(chunks) or json.dumps(getattr(result, "structuredContent", {}) or {})


async def ask_weather_agent(question: str, settings: Settings | None = None) -> str:
    config = settings or Settings.from_env()
    if not config.openai_api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not configured. Set it in .env before running the agent."
        )

    llm = AsyncOpenAI(api_key=config.openai_api_key)
    headers = {"Authorization": f"Bearer {config.auth_token}"} if config.auth_token else {}

    async with httpx2.AsyncClient(headers=headers, timeout=30.0) as http_client:
        transport = streamable_http_client(config.server_url, http_client=http_client)
        async with Client(transport) as mcp_client:
            tool_result = await mcp_client.list_tools()
            available_tools = _mcp_tools_to_openai(tool_result.tools)
            messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": (
                        "You are a weather assistant. Use the connected MCP tools for "
                        "weather alerts and forecasts. NWS data covers US locations only. "
                        "Do not invent current weather information."
                    ),
                },
                {"role": "user", "content": question},
            ]

            for _ in range(6):
                completion = await llm.chat.completions.create(
                    model=config.openai_model,
                    messages=messages,
                    tools=available_tools or None,
                    tool_choice="auto" if available_tools else None,
                )
                message = completion.choices[0].message
                assistant_message: dict[str, Any] = {
                    "role": "assistant",
                    "content": message.content,
                }
                if message.tool_calls:
                    assistant_message["tool_calls"] = [
                        call.model_dump(exclude_none=True) for call in message.tool_calls
                    ]
                messages.append(assistant_message)

                if not message.tool_calls:
                    return message.content or "The model returned an empty response."

                for call in message.tool_calls:
                    arguments = json.loads(call.function.arguments or "{}")
                    result = await mcp_client.call_tool(call.function.name, arguments)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": _tool_result_to_text(result),
                        }
                    )

            return "I reached the tool-call limit before producing a final answer."


async def _async_main() -> None:
    load_dotenv()
    config = Settings.from_env()
    print("Weather AI agent connected to:", config.server_url)
    print("Ask a weather question (type 'exit' to quit).")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question.lower() in {"exit", "quit"}:
            return
        if not question:
            continue
        try:
            print("\nAssistant:", await ask_weather_agent(question, config))
        except Exception as exc:
            log.exception("Agent request failed")
            print(f"\nAgent error: {exc}")


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_async_main())


if __name__ == "__main__":
    main()
