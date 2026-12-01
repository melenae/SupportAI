# SupportAI

SupportAI is a customer support workspace for the fictional NovaTech Store. It combines ticket operations, authenticated operator access, an OpenAI support agent, and a Qdrant-backed knowledge base. Demo data is migrated from the earlier SQLite MVP without replacing the source database.

## Screenshots

![SupportAI dashboard](docs/2026-11-26_16-41-55.png)

## Features

- Authenticated admin/operator roles, HttpOnly sessions, CSRF checks, login throttling, and admin account management.
- PostgreSQL persistence using SQLAlchemy 2 and Alembic.
- OpenAI structured support responses and bounded tool calling, with mock provider for tests.
- PDF, DOCX, TXT, and Markdown ingestion; paragraph-aware chunks; OpenAI `text-embedding-3-small`; Qdrant similarity retrieval and verified citations.
- Existing ticket inbox, customer/order context, internal notes, handoff, refund approval records, and analytics.
- SQLite-to-PostgreSQL migration command preserving the earlier demo records.

## Stack

Python 3.14, FastAPI, Pydantic, SQLAlchemy 2, psycopg 3, Alembic, PostgreSQL, OpenAI Python SDK, Qdrant HTTP API, httpx, pytest, and the existing vanilla JS/CSS frontend.

## Setup (PowerShell)

This machine's Python 3.14.6 executable is at `$env:LOCALAPPDATA\Python\bin\python.exe`; the `python` command may resolve to PyManager first. From the repository root:

```powershell
& "$env:LOCALAPPDATA\Python\bin\python.exe" -m venv backend\.venv
& backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env   # only if you do not already have a .env
```

Keep the existing API key in `.env` or the process environment; never paste it into source files. Set `AI_PROVIDER=openai`, `DATABASE_URL`, `BOOTSTRAP_ADMIN_EMAIL`, and a unique `BOOTSTRAP_ADMIN_PASSWORD` of at least 14 characters. `COOKIE_SECURE=true` is required behind HTTPS; keep it false for local HTTP development.

Start local services and initialize the app:

```powershell
docker compose up -d --wait
Push-Location backend
.\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m app.reindex
Pop-Location
```

To preserve the records from the previous demo, first inspect the source and target with `backend\.venv\Scripts\python.exe backend\migrate_legacy.py --dry-run`, then run `backend\.venv\Scripts\python.exe backend\migrate_legacy.py` after Alembic has created the PostgreSQL schema. The importer refuses to write into a target that already has customer rows. It leaves the source SQLite file untouched. If the target is already seeded, use a fresh PostgreSQL database for this one-time import.

Start the app:

```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open [http://localhost:8000](http://localhost:8000). If bootstrap-admin variables are not configured, create the first admin interactively with `Push-Location backend; ..\.venv\Scripts\python.exe -m app.cli; Pop-Location`.

## Tests

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
```

Tests use an isolated SQLite database, mock provider behavior, and no payment processor. PostgreSQL/Qdrant integration requires Docker Desktop to be running.

## Environment

See [.env.example](.env.example). All secrets are read server-side and are excluded from logs and API responses. Qdrant can also use `QDRANT_API_KEY` when configured.

## Known limitations

- The legacy SQLite-to-PostgreSQL importer is a one-time copy command; it does not synchronize records after import.
- This is a single-workspace product. Operator/admin RBAC protects the workspace, but customer-facing identity verification and multi-tenant isolation are not implemented.
- Qdrant is accessed through its REST API using httpx rather than the official Qdrant Python SDK.
- Scanned PDFs without an OCR text layer fail ingestion with a visible failure status.
- No payment processor is connected. AI may create a pending refund request; an admin approval only changes the demo record.
- External OpenAI and Docker-backed Qdrant/PostgreSQL checks require network access and a running Docker daemon; the local unit/API suite does not depend on them.
