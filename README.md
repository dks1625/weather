# Weather MCP Server

A small [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server that gives an AI assistant two tools backed by the US National Weather Service (NWS) API. Built with Claude as my first MCP project.

## Tools

| Tool | Input | Returns |
|---|---|---|
| `get_alerts` | Two-letter US state code, e.g. `CA` | Active weather alerts for that state |
| `get_forecast` | `latitude`, `longitude` | The next five forecast periods |

The assistant fills in the tool arguments itself. If you ask for the forecast in a city, it works out the coordinates before calling `get_forecast`; alerts take a state code directly.

## Example prompts

- "What weather alerts are active in California?"
- "What is the forecast for Sacramento over the next few days?"

## Setup

Requires Python 3.15+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/dks1625/weather.git
cd weather
uv sync
```

The NWS API is free but asks callers to identify themselves. Set a contact email:

```bash
export NWS_CONTACT_EMAIL="you@example.com"
uv run weather
```

The server speaks MCP over STDIO, so running it by hand just waits for a client.

## Use with Claude Desktop

Add this to `claude_desktop_config.json`, using the absolute path to your clone:

```json
{
  "mcpServers": {
    "weather": {
      "command": "uv",
      "args": ["--directory", "/ABSOLUTE/PATH/TO/weather", "run", "weather"],
      "env": { "NWS_CONTACT_EMAIL": "you@example.com" }
    }
  }
}
```

Restart Claude Desktop, then ask a weather question.

## Notes

- NWS data covers US locations only.
- Logs go to stderr because stdout is reserved for MCP messages.
