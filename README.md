# bcx — Governed Medical Agent

A LangChain/LangGraph medical assistant agent with role-based data governance
powered by Microsoft's [Agent Governance Toolkit](https://pypi.org/project/agent-governance-toolkit/).
Every database query the agent runs is checked against a per-role policy
(`admin` / `doctor` / `nurse`) defined in YAML, so the same agent behaves
differently depending on who is using it.

Two ways to use it are included: a terminal chat (`main.py`) and a Streamlit
web UI (`medical/streamlit_app.py`).

## Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) for dependency management
- Docker Desktop (to run the PostgreSQL database)
- A model credential — either:
  - a GitHub personal access token with access to [GitHub Models](https://docs.github.com/en/github-models), or
  - an OpenAI API key

## Setup

1. **Install dependencies**

   ```powershell
   uv sync
   ```

2. **Configure credentials**

   Create `agent_factory/.env` with your model credential:

   ```env
   GITHUB_TOKEN="<your GitHub personal access token>"
   ```

   If `GITHUB_TOKEN` isn't set, [agent_factory/factory.py](agent_factory/factory.py)
   falls back to `ChatOpenAI`'s default behavior, which reads the standard
   `OPENAI_API_KEY` environment variable instead.

   > **Never commit `.env` files.** They hold live secrets and are excluded
   > via [.gitignore](.gitignore).

3. **Start the medical database**

   [medical/docker-compose.yml](medical/docker-compose.yml) starts a
   PostgreSQL instance and automatically seeds it from
   [medical/init.sql](medical/init.sql) (schema) and
   [medical/populate.sql](medical/populate.sql) (sample data):

   ```powershell
   docker compose -f medical/docker-compose.yml up -d
   ```

   This exposes Postgres on `localhost:5432` (db `medical_db`, user/password
   `postgres`/`postgres`). To point the app at a different database, set
   `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` — see
   [medical/db/connection.py](medical/db/connection.py).

## Running the agent

### Option A — terminal chat

```powershell
uv run python main.py
```

Prompts for a role (`admin` / `doctor` / `nurse`) and a username, then starts
an interactive chat loop. Type `exit` to quit.

### Option B — Streamlit web UI

```powershell
uv run streamlit run medical/streamlit_app.py
```

Opens a browser chat interface (default `http://localhost:8501`) with a
sidebar to pick username/role/approval password, expandable panels showing
each tool call and its governance decision, and a "New conversation" button.
Switching roles in the sidebar rebuilds the agent against that role's
policy — see the note at the top of
[medical/streamlit_app.py](medical/streamlit_app.py) for how that works and
its single-session limitation.

## Governance policies

Per-role permissions live in
[medical/tools/patient/policy/{admin,doctor,nurse}.yaml](medical/tools/patient/policy/):

- **Nurse** — read-only (`SELECT`) access.
- **Doctor** — can update medical fields directly; updating non-medical
  fields or deleting a record requires admin approval.
- **Admin** — can view/update non-medical fields only. Medical fields are
  automatically stripped out of any `SELECT` result (never returned), and
  updating a medical field requires doctor approval.

Cross-role approvals use a demo-only shared password
(`MEDICAL_ADMIN_APPROVAL_PASSWORD` / `DOCTOR_APPROVAL_PASSWORD` env vars,
defaulting to `admin123` / `doctor123` — see
[medical/tools/patient/sql_tool.py](medical/tools/patient/sql_tool.py)).
This is a weak approximation of a real approval workflow and should not be
used with real patient data.

## Logs

Each run writes a per-session tool-call log to `logs/<session-id>.log`
(see [agent_factory/middleware.py](agent_factory/middleware.py)).

## Optional extras

[container/](container/) holds an optional Langfuse tracing stack and a
separate Postgres instance for a cal.com scheduling integration
([persistence/](persistence/), not currently wired into the agent). Start /
stop / destroy them via the scripts in
[container/scripts/](container/scripts/) — configure `container/.env`
first.
