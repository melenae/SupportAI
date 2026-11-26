# SupportAI

SupportAI is a working, local-first customer support operations demo for the fictional NovaTech Store. It includes a persisted ticket inbox, a deterministic AI agent, knowledge search with citations, guarded demo tools, human handoff, refund approval, analytics, and a responsive web UI.

> **Implementation note:** This workspace did not have an available Python runtime and network access to install packages was unavailable. The runnable MVP therefore uses Node.js 24 and its built-in SQLite driver, with no npm dependencies. `docker-compose.yml` provides the requested PostgreSQL and Qdrant services as optional infrastructure, but this app currently persists to SQLite and uses local lexical retrieval. It does not connect those services or claim vector retrieval.

## Screenshots

![Main Screen](docs/2026-11-26_16-41-55.png)

![Main Screen](docs/2026-11-26_16-42-12.png)

![Main Screen](docs/2026-11-26_16-42-37.png)

## Features

- Database-backed overview, inbox, ticket status and priority, assignment, notes, messages, and AI/human ownership.
- Deterministic mock agent with intent/category classification, order lookups, grounded local document retrieval, citations, and escalation.
- Seven seeded policy documents and document search/ingestion in paragraph-aware chunks.
- Demo-only refunds that remain pending until an operator approves or rejects them.
- Customer and order views and analytics computed from persisted records.
- Settings page with mock provider label and configurable retrieval/confidence values.
- 27 deterministic API workflow tests using an isolated SQLite database.

## Technology

Node.js 24, built-in `node:sqlite`, HTTP server, vanilla JavaScript/CSS SPA, Node test runner, optional PostgreSQL/Qdrant Docker Compose services.

## Start locally

Requirements: Node.js 22 or newer (Node 24 recommended). No package installation is required.

```sh
Copy-Item .env.example .env   # PowerShell; optional
npm run seed                  # Seed backend/data/supportai.db
npm start                     # http://localhost:8000
```

The server also seeds an empty database at startup. To reset the demo, stop the server, delete `backend/data/supportai.db`, and start again. For optional infrastructure run `docker compose up -d`; this MVP will continue using SQLite until a PostgreSQL/Qdrant adapter is implemented.

## Environment

See [.env.example](.env.example). The working demo uses `PORT`, `DATABASE_PATH`, and `AI_PROVIDER=mock`. The OpenAI and Qdrant variables are reserved for future provider integration; providing an API key does not currently switch the agent to a live model. No secrets are bundled or sent to the browser.

## Demo scenarios

- Open **Inbox**, select “Where is my order NT-2401?” and press **Run AI** to see order and tracking tool records.
- Select a return request and run AI to check delivered-order eligibility and open a return.
- Ask about warranty or shipping to see retrieved policy chunks and citations.
- Run AI on a human request or account incident to create an escalation.
- Create a refund through `POST /api/v1/refunds`; it stays pending until `/approve` or `/reject` is called.
- Use **Take over** and then try **Run AI** to verify the human ownership guard; **Resume AI** explicitly returns control.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API.md](docs/API.md), and [docs/AI_ENGINEERING.md](docs/AI_ENGINEERING.md). The frontend calls a versioned REST API served by the same Node process. SQLite holds all demo entities and interactions.

## Tests

```sh
npm test
```

The suite covers database-backed routes and core workflows. It does not require external services, API keys, or a production DB.

## Known limitations

- The current runtime is Node/SQLite rather than Python/FastAPI/PostgreSQL/SQLAlchemy/Alembic. The DB schema is initialized at startup, not migrated by Alembic.
- AI is deterministic mock logic. There is no live OpenAI SDK/provider or model tool-call loop yet.
- Retrieval uses token overlap against local chunks. There are no embeddings, Qdrant writes, PDF/DOCX text extraction, or multipart uploads. The UI accepts pasted document text with supported filename extensions.
- User authentication, roles, and tenant isolation are not implemented; this is a single-workspace demo and must not be exposed as a production service.
- The dashboard's small weekly chart is illustrative; aggregate counts, categories, resolution, escalations, and tool usage are database-derived. No per-ticket latency telemetry is collected.
- Refund approval changes the demo request status only; no payment processor is connected.

## Next improvements

Add a Python/FastAPI deployment target with PostgreSQL migrations, OpenAI SDK structured/tool calling, Qdrant embeddings and ingestion for PDF/DOCX, authenticated operator roles, and time-series latency instrumentation.
