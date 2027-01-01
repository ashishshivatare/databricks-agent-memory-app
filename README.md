# Agent Memory Store: A Databricks App with Lakebase

A Streamlit-based Databricks App that uses **Lakebase** (managed Postgres) as persistent memory for an AI agent. The app stores conversations, messages and long-term facts, all backed by OAuth token rotation so credentials never expire.

## What it does

| Feature | Description |
|---------|-------------|
| **Conversations** | Create, list and delete chat sessions |
| **Messages** | Store every user and assistant message with timestamps |
| **Long-term memory** | Extract and recall facts across sessions |
| **OAuth rotation** | Fresh Databricks OAuth token on every new database connection |
| **Scale to zero** | Lakebase pauses when idle, starts in under a second |

## Project structure

```
databricks-agent-memory-app/
  app.py             # Streamlit UI + agent logic
  db.py              # Lakebase connection pool with OAuth rotation
  schema.sql         # Database tables (run once in Lakebase SQL Editor)
  app.yaml           # Databricks Apps runtime config
  requirements.txt   # Python dependencies
  README.md          # This file
```

## Prerequisites

- A Databricks workspace with **Lakebase Postgres** and **Databricks Apps** enabled
- Databricks CLI installed (`pip install databricks-cli`)
- Python 3.9 or later (for local testing)

## Setup (step by step)

### 1. Create a Lakebase project

Open the Databricks workspace. Click the app switcher, select **Lakebase Postgres**, and create a new project (e.g. `agent-memory-db`). Wait for the compute to become active (about 1 minute).

### 2. Run the schema

Open the Lakebase **SQL Editor**. Paste the contents of `schema.sql` and run it. Replace every `<DATABRICKS_CLIENT_ID>` with your app's service principal client ID (a UUID, found on the app's Environment tab after you create the app in step 3).

### 3. Create the Databricks App

In the workspace, go to **Apps** and click **Create**. Pick a template (e.g. Streamlit Hello World) and name the app (e.g. `agent-memory`). After creation, note the `DATABRICKS_CLIENT_ID` on the Environment tab.

### 4. Update `app.yaml`

Fill in the placeholders:

| Placeholder | Where to find it |
|-------------|-----------------|
| `<your-endpoint-hostname>` | Lakebase Connect modal, PGHOST value |
| `<DATABRICKS_CLIENT_ID>` | App Environment tab |
| `projects/<project-id>/branches/<branch-id>/endpoints/<endpoint-id>` | Lakebase branch Computes tab, click **Get ID**, select **Copy resource name** |

### 5. Test locally

```bash
# Authenticate
databricks auth login

# Set environment variables (use YOUR email for local testing, not the SP)
export PGHOST="<your-endpoint-hostname>"
export PGDATABASE="databricks_postgres"
export PGUSER="your.email@company.com"
export PGPORT="5432"
export PGSSLMODE="require"
export ENDPOINT_NAME="projects/<project-id>/branches/<branch-id>/endpoints/<endpoint-id>"

# Install and run
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501.

### 6. Deploy

```bash
# Upload files to workspace
databricks sync . /Workspace/Users/<your-email>/agent-memory-app

# Deploy
databricks apps deploy agent-memory \
  --source-code-path /Workspace/Users/<your-email>/agent-memory-app
```

Wait 2 to 3 minutes. Access the app at the URL shown in the deployment output.

## Usage

| Command in chat | What happens |
|----------------|-------------|
| `remember: city = Pune` | Stores a long-term memory |
| `recall: city` | Retrieves matching memories |
| Any other text | Demo echo (replace with your LLM) |

## Extending the app

Replace the `agent_respond()` function in `app.py` with a call to your LLM of choice:

- **Databricks Foundation Model API**: call `w.serving_endpoints.query(...)` with the conversation history and memories as context.
- **LangGraph**: use `AsyncCheckpointSaver` from `databricks_langchain` for thread-based state.
- **OpenAI Agents SDK**: wrap the agent with Lakebase-backed short-term memory using the `agent-openai-advanced` template.

## Cloud support

Lakebase is GA on **AWS** and **Azure**, and in Beta on **GCP**. The code is the same across clouds; only the `PGHOST` hostname and `ENDPOINT_NAME` values differ.

## References

- [Connect a custom Databricks app to Lakebase](https://docs.databricks.com/aws/en/oltp/projects/tutorial-databricks-apps-autoscaling)
- [Connect external app to Lakebase using SDK](https://docs.databricks.com/aws/en/oltp/projects/external-apps-connect)
- [Configure app.yaml](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/app-runtime)
- [Self-managed agent memory (Lakebase)](https://docs.databricks.com/aws/en/agents/agent-memory/self-managed-memory)
- [Lakebase Postgres](https://docs.databricks.com/aws/en/oltp/projects/)
