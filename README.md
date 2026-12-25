# ChatPilot AI Backend

FastAPI backend for ChatPilot AI. It provides authenticated chat, document retrieval, multimodal analysis, research, and MCP tool integrations. PostgreSQL stores application data, and LangGraph uses PostgreSQL for agent checkpoints.

## Features

- User registration, login, projects, and conversations
- Chat with Gemini and retrieval augmented generation over uploaded documents
- Document processing, chunk embeddings, and scoped document search
- Image and video analysis
- Web and research agent endpoints
- MCP server connections, tool permissions, approvals, execution, and audit logs
- Alembic database migrations

## Requirements

- Python 3.11 or later
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL accessible by the application and LangGraph checkpoint connections
- API credentials for the external services you plan to use

The database needs permission to install the PostgreSQL `vector` extension when applying the document embedding migrations.

## Local setup

Clone the repository and enter the backend directory. Then install dependencies:

```bash
uv sync --frozen
```

Create a local environment file from the example:

```bash
cp .env.example .env
```

Edit `.env` and provide real values for the required settings. Do not commit `.env` or put real credentials in `.env.example`.

Important settings include:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Async SQLAlchemy PostgreSQL connection |
| `LANGGRAPH_DATABASE_URL` | PostgreSQL connection used for LangGraph checkpoints |
| `GEMINI_API_KEY` | Gemini chat, image, video, and embedding features |
| `TAVILY_API_KEY` | Web research features |
| `JWT_SECRET_KEY` | Signing authentication tokens; use a long random value |
| `MCP_ENCRYPTION_KEY` | Fernet key used to encrypt MCP credentials |
| `CORS_ORIGINS` | Comma-separated frontend origins, for example `http://localhost:5173` |

Generate the two application secrets with Python after installing dependencies:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Use the first output for `JWT_SECRET_KEY` and the second for `MCP_ENCRYPTION_KEY`.

## Database setup

Apply migrations before starting the API:

```bash
uv run alembic upgrade head
```

To see the current migration revision:

```bash
uv run alembic current
```

## Run the API

Start Uvicorn in development mode:

```bash
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

The API is available at `http://localhost:8001`. Interactive API docs are at `http://localhost:8001/docs`, and the OpenAPI schema is at `http://localhost:8001/openapi.json`.

The application connects to PostgreSQL during startup to initialize the LangGraph checkpoint manager. Both database URLs must be configured and reachable for the API to start.

## Tests

Run the test suite with:

```bash
uv run pytest
```

## Deploy to Render

Create a Python web service connected to this repository. Example commands:

**Build command**

```bash
uv sync --frozen
```

**Pre-deploy command**

```bash
uv run alembic upgrade head
```

**Start command**

```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Add the required environment variables in Render’s service settings, and set `CORS_ORIGINS` to the exact deployed frontend origin. Keep credentials out of GitHub.

Uploaded files currently use local filesystem storage under `UPLOAD_DIR`. Configure persistent storage or move uploads to object storage before relying on uploaded documents or videos in production; local files may not survive instance replacement or redeployment.

MCP recovery is exposed as a worker function and does not start an automatic loop inside FastAPI. Run it from a single external scheduled worker if automatic recovery is enabled.
