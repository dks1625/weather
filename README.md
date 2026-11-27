# Weather MCP Server

My first Model Context Protocol (MCP) project, built in collaboration with Claude. The server provides weather alerts and forecasts for a U.S. state, using its name or state code as input.

## Features

- Retrieve weather alerts for a state.
- Get a forecast for up to five days.
- Look up a region using a state name or state code.

## Example prompts

- “What weather alerts are active in California?”
- “Show me the forecast for CA for the next five days.”

## Getting started

Configure this server in your MCP-compatible client according to the server's runtime and configuration requirements. Set any API credentials or environment variables required by the configured weather data source.

Once connected, ask the client for alerts or a forecast and provide a state name or code. Forecasts are available for up to five days.

## Notes

- Use the state-code format expected by the server (for example, `CA` for California).
- Available information depends on the weather data source and the region's current conditions.
- Update email for auth purposes for the NSW weather API
