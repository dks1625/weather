# Weather MCP Server

A Python MCP server that exposes weather alerts and forecasts from the US National Weather Service (NWS). It supports both local **STDIO** connections and **Streamable HTTP**, and includes a separate Python agent that uses an OpenAI model to select and call the MCP tools.

This is a hands-on project for learning MCP server development, transport choices, API integration, containerization, automated checks, and the preparation of an Azure deployment. The application has been tested locally. The Azure template has been compiled, but the project has **not** been deployed to Azure.

## What it does

The server exposes two tools:

| Tool | Input | Behaviour |
|---|---|---|
| `get_alerts` | Two-letter US state or territory code | Retrieves active NWS alerts for that area |
| `get_forecast` | Latitude and longitude | Looks up the NWS forecast endpoint for the coordinates and returns up to five forecast periods |

NWS data is for US locations. Coordinates outside NWS coverage will not return a forecast.

The NWS API is public and does not require an API key. Requests identify the application through a configurable User-Agent contact email.

## Architecture

### Shared server and two transports

The weather logic is shared. The transport determines how an MCP client connects to the server.

```text
                         +-------------------------+
                         |    Weather functions    |
                         |  get_alerts / forecast  |
                         +------------+------------+
                                      |
                              +-------+-------+
                              |   MCP server  |
                              +-------+-------+
                                      |
                    +-----------------+-----------------+
                    |                                   |
                 STDIO                           Streamable HTTP
          Local MCP host launches                HTTP endpoint
             server process                         /mcp
                    |                                   |
          Claude Desktop / Inspector          Bearer-token middleware
                                                        |
                                                Remote MCP client
```

- **STDIO** is intended for a local MCP host that starts the server as a child process and communicates over standard input/output. It does not expose a network listener.
- **Streamable HTTP** exposes the MCP endpoint at `/mcp`. It is the transport used by Docker and the planned Container Apps deployment.
- `/healthz` is a separate health endpoint. It is intentionally public so container and platform health probes can reach it.

### Optional AI agent

The separate `weather-agent` command is a client of the HTTP MCP server. It discovers tools from the MCP server, converts their input schemas into OpenAI function-tool definitions, sends the user's question to an OpenAI model, executes any requested tool calls through the MCP client, and returns the model's final response.

```text
User
 |
 v
weather-agent
 |
 +----> OpenAI Chat Completions (tool selection)
 |
 +----> MCP client ----HTTP----> weather-mcp /mcp
                                  |
                                  v
                           NWS weather tools
                                  |
                                  v
                         api.weather.gov
```

The agent is optional. Running the MCP server and using its tools does not require an OpenAI API key. Running the agent does require one and may incur model API usage charges.

## Technology

| Area | Technology | Use |
|---|---|---|
| Language | Python | Server, tools and agent |
| MCP | MCP Python SDK | Tool registration and client/server communication |
| HTTP requests | `httpx2` | Asynchronous calls to the NWS API and MCP HTTP client |
| HTTP runtime | Uvicorn / Starlette components from the MCP SDK | Streamable HTTP application |
| Configuration | `python-dotenv` and environment variables | Local settings and secrets |
| LLM client | OpenAI Python SDK | Optional agent tool-calling loop |
| Dependency/build tool | uv | Environment, lockfile and package build |
| Quality checks | pytest and Ruff | Tests, linting and formatting |
| Containers | Docker and Docker Compose | Reproducible local HTTP runtime |
| CI | GitHub Actions | Lint, test and package build |
| Cloud template | Azure Bicep | Describes a possible Azure Container Apps deployment |

## Repository layout

```text
.
├── .github/workflows/ci.yml
├── infra/
│   └── azure/
│       ├── container-app.bicep
│       └── container-app.json
├── src/
│   └── weather/
│       ├── agent.py
│       ├── config.py
│       ├── main.py
│       ├── server.py
│       └── tools.py
├── tests/
│   ├── test_server.py
│   └── test_tools.py
├── .env.example
├── compose.yaml
├── Dockerfile
├── pyproject.toml
└── uv.lock
```

- `tools.py` contains NWS request handling and the two weather operations.
- `server.py` registers MCP tools, exposes the health route, and creates the HTTP application.
- `main.py` selects STDIO or HTTP at startup.
- `config.py` loads environment-based settings.
- `agent.py` implements the optional OpenAI-backed MCP client.
- `tests/` contains unit tests for the tools and HTTP authentication/health behaviour.
- `infra/azure/` contains the Azure infrastructure template and its compiled ARM JSON output.

## Requirements

- Python version supported by the project: **3.15 or later** (`pyproject.toml`).
- [uv](https://docs.astral.sh/uv/) for Python environment and package management.
- Docker Desktop if you want to run the container.
- An OpenAI API key only if you want to run the optional agent.
- An NWS contact email for identifying API requests.

## Local setup

Clone the repository or work from your local project directory:

```powershell
uv sync --extra dev
Copy-Item .env.example .env
```

Edit `.env` and set at least:

```dotenv
NWS_CONTACT_EMAIL=you@example.com
MCP_AUTH_TOKEN=replace-with-a-long-random-secret
```

Set `OPENAI_API_KEY` only if you intend to run the agent. Do not commit `.env` or share it. The `.env.example` file contains placeholders.

## Run with STDIO

```powershell
uv run weather-mcp --transport stdio
```

Use this mode when a local MCP host launches the server process and communicates over STDIO. The server does not listen on port 8000 in this mode.

For an MCP Inspector session, select the STDIO transport and launch the command above (or configure the Inspector to run the project command in the project directory).

## Run with Streamable HTTP

Start the server:

```powershell
uv run weather-mcp --transport http
```

By default, the local endpoints are:

- MCP: `http://127.0.0.1:8000/mcp`
- Health: `http://127.0.0.1:8000/healthz`

Check health:

```powershell
Invoke-RestMethod http://localhost:8000/healthz
```

When `MCP_AUTH_TOKEN` is non-empty, requests to the MCP route must include:

```http
Authorization: Bearer <your-token>
```

The health route is deliberately excluded from this authentication check so health probes can access it. An HTTP GET to `/mcp` by itself is not a complete MCP tool invocation; use an MCP client such as MCP Inspector to establish the session and call tools.

For MCP Inspector, choose **Streamable HTTP**, use `http://127.0.0.1:8000/mcp`, and add the bearer-token header.

## Run the optional AI agent

The agent connects to an already-running Streamable HTTP server. In `.env`, configure:

```dotenv
MCP_SERVER_URL=http://localhost:8000/mcp
MCP_AUTH_TOKEN=the-same-token-used-by-the-server
OPENAI_API_KEY=your-openai-api-key
OPENAI_MODEL=gpt-4o-mini
```

Start the HTTP server in one terminal. In another terminal run:

```powershell
uv run weather-agent
```

The agent asks the model to choose from the MCP tools discovered at runtime. When the model requests a tool, the agent sends the call to the MCP server and returns the tool result to the model. The code limits the tool-call loop to six iterations.

The agent uses the OpenAI Chat Completions API. Model API usage may be billable. The MCP server itself does not need an LLM to serve tool calls.

## Run with Docker Compose

Create and configure `.env` first, then:

```powershell
docker compose up --build
```

Check the health endpoint:

```powershell
Invoke-RestMethod http://localhost:8000/healthz
```

Stop the service:

```powershell
docker compose down
```

The container runs the HTTP transport. The Compose configuration sets `MCP_HOST=0.0.0.0` so the process listens on the container network interface and can receive traffic forwarded from the host.

## Configuration

| Variable | Purpose | Default / note |
|---|---|---|
| `NWS_API_BASE` | NWS API base URL | `https://api.weather.gov` |
| `NWS_CONTACT_EMAIL` | Contact identity in the NWS User-Agent | Set to a real contact email |
| `MCP_HOST` | HTTP bind address | `127.0.0.1`; Docker overrides to `0.0.0.0` |
| `MCP_PORT` | HTTP port | `8000` |
| `MCP_ENDPOINT_PATH` | Streamable HTTP route | `/mcp` |
| `MCP_HEALTH_PATH` | Health route | `/healthz` |
| `MCP_AUTH_TOKEN` | Optional shared bearer token for HTTP | Empty means HTTP auth is disabled |
| `MCP_ALLOWED_HOSTS` | Host allowlist used by MCP transport security | Localhost entries in `.env.example`; configure the deployed hostname for Azure |
| `MCP_SERVER_URL` | URL used by the optional agent | `http://localhost:8000/mcp` |
| `OPENAI_API_KEY` | OpenAI credential for the agent | Required only for the agent |
| `OPENAI_MODEL` | Model used by the agent | `gpt-4o-mini` |

## Tests and local quality checks

Run the checks from the project root:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
uv build
```

The tests cover input validation, formatting of NWS alert data, forecast request flow, health route behaviour, and bearer-token handling. Unit tests use controlled/mocked responses where appropriate; they are distinct from the live NWS calls performed during manual MCP Inspector testing.

## Azure deployment preparation

The project includes `infra/azure/container-app.bicep`. It describes:

- A Log Analytics workspace.
- A Container Apps managed environment.
- A reference to an existing Azure Container Registry.
- A user-assigned managed identity for image pulls.
- An `AcrPull` role assignment on the registry.
- A Container App with HTTPS ingress on port 8000.
- A secret-backed `MCP_AUTH_TOKEN` setting.
- Liveness and readiness probes against `/healthz`.
- A minimum replica count of zero and maximum of one.

The Container App uses the user-assigned identity for ACR image pulls. This is a registry authentication mechanism; it is not an application identity for retrieving arbitrary secrets from Key Vault.

The MCP bearer token is supplied as a secure Bicep parameter and stored as a Container Apps secret by this template. **The current template does not integrate Azure Key Vault or retrieve the MCP token from Key Vault.** If Key Vault-backed secret references are added later, document and configure that separately.

### What a real deployment would still require

1. An Azure subscription and resource group.
2. An existing Azure Container Registry in the resource group expected by the template.
3. A Docker image pushed to that registry.
4. Sufficient Azure permissions to create resources and role assignments.
5. Deployment parameter values, including the registry name/server, image reference, NWS contact email and a strong MCP bearer token.
6. A review of the ACR authorization mode. The template assigns the registry-scoped `AcrPull` role and assumes the registry uses the standard RBAC permission model.
7. Verification of the deployed Container App hostname against the app's `MCP_ALLOWED_HOSTS` setting.
8. A live post-deployment MCP Inspector test.

Compile the template without deploying:

```powershell
az bicep build --file .\infra\azure\container-app.bicep
```

This command compiles Bicep to an ARM JSON template. It does not create Azure resources.

No Azure deployment is performed by the project or its CI workflow. Cloud resources can incur charges, including registry storage, Log Analytics ingestion/retention, and Container Apps usage. Scale-to-zero does not mean every associated Azure service is free.

## CI workflow

The GitHub Actions workflow runs on pushes and pull requests to `main` or `master`, and can also be started manually. It:

1. Checks out the repository.
2. Sets up Python and uv.
3. Installs the project and development dependencies.
4. Runs Ruff linting and formatting checks.
5. Runs pytest.
6. Builds the Python package.

It does not build or push a Docker image, authenticate to Azure, or deploy infrastructure.

## Authentication and security notes

The HTTP route uses a small static bearer-token middleware implemented in the application. The comparison uses `hmac.compare_digest`. This is a shared-secret guard, not OAuth 2.1 and not Microsoft Entra ID authentication.

The token is optional in the current application configuration. If it is empty, the HTTP MCP route is not protected and the server logs a warning. Set a strong token before exposing the endpoint beyond a trusted local environment.

The Azure template stores the supplied token as a Container Apps secret. The user-assigned managed identity in the template is used for pulling the container image from ACR; it does not automatically grant access to Key Vault or other Azure services.

## Current status and scope

**Verified locally:** Python tests, Ruff checks, package build, STDIO tool discovery and execution, Streamable HTTP tool discovery and execution, Docker image/runtime, Docker Compose health check, and Bicep compilation.

**Not verified:** a live Azure deployment or a cloud-hosted MCP session. The Bicep template is prepared for a deployment, but cloud runtime behaviour still needs to be tested after someone provisions the Azure resources.

The project is intended as a learning and portfolio project. It demonstrates implementation and local validation of the listed components; it should not be described as a production service or as having a successful Azure deployment.
