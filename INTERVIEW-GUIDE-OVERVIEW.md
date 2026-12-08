# Weather MCP Server — Interview Preparation Guide

This guide is based on the uploaded project archive and the local validation history. It distinguishes implemented features from future work.

## 60-second introduction

I built a Python MCP server exposing NWS active alerts by state and forecasts by coordinates. It supports STDIO for local MCP hosts and Streamable HTTP for remote clients. I added optional static bearer-token protection, a public health endpoint, Docker/Compose packaging, tests, Ruff checks and GitHub Actions CI. A separate Python agent discovers MCP tools and uses OpenAI Chat Completions tool calling to invoke them. I also prepared an Azure Container Apps Bicep template with ACR image pulls through a user-assigned managed identity. The application has been validated locally and the Bicep template compiled; Azure deployment has not been performed.

## Interviewer groups

The accompanying DOCX contains the full question bank and detailed answers for:
1. Python / Backend Engineer
2. AI / MCP Engineer
3. DevOps / Cloud Engineer
4. Security Engineer
5. Engineering Manager / Project Discussion

It also includes architecture walkthroughs, request flows, command explanations, tricky follow-ups, claims to avoid, a portfolio description and a mock interview drill.

## Facts to state accurately

- Tools: `get_alerts(state)` and `get_forecast(latitude, longitude)`.
- Transports: STDIO and Streamable HTTP (`/mcp`).
- Health route: `/healthz`, intentionally public for probes.
- HTTP authentication: optional static bearer-token middleware, not OAuth 2.1.
- Agent: MCP client using OpenAI Chat Completions function tools; it is not an MCP server.
- Cloud: Bicep describes Azure Container Apps and ACR image pulls using a user-assigned managed identity with `AcrPull`.
- The MCP token is supplied as a secure Bicep parameter and stored as a Container Apps secret.
- No Azure Key Vault integration is implemented.
- Local validation completed; Azure deployment and cloud endpoint testing have not been performed.
- Local development can be done without Azure resources. OpenAI API use and any future Azure deployment may incur charges.
