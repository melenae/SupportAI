# Architecture

```mermaid
flowchart LR
  Operator[Authenticated browser] --> UI[Existing JS/CSS SPA]
  UI --> API[FastAPI REST + session/CSRF]
  API --> Agent[Agent orchestration + guarded tools]
  API --> PG[(PostgreSQL / SQLAlchemy)]
  Agent --> OpenAI[OpenAI SDK: chat + embeddings]
  Agent --> Qdrant[(Qdrant vector collection)]
  API --> Extract[PDF/DOCX/TXT/Markdown extraction]
  Extract --> PG
  Extract --> OpenAI
  Extract --> Qdrant
```

## Runtime flow

The same-origin SPA signs in through `/api/v1/auth/login`; the API sets a server-side session token in an HttpOnly cookie and provides a CSRF token. All application endpoints require a valid session. Role dependencies separately protect administrator operations. SQLAlchemy async sessions connect to PostgreSQL. Alembic owns schema changes; demo data is an explicit CLI task.

## Ingestion and retrieval

An administrator uploads a supported document. The API validates type/size, extracts text, chunks it near 900 characters with 150-character overlap, obtains `text-embedding-3-small` vectors in bounded batches, writes chunk metadata to PostgreSQL, and upserts vectors and evidence payload to Qdrant. Document state tracks processing, ready, or failed. Deletion removes Qdrant points before deleting metadata. Search embeds the query and asks Qdrant for similarity-ranked chunks with optional category filter. Citations are derived only from returned payloads.

## Agent lifecycle

```mermaid
sequenceDiagram
  participant O as Operator
  participant A as FastAPI agent
  participant P as PostgreSQL
  participant Q as Qdrant
  participant L as OpenAI
  O->>A: Process ticket
  A->>P: Check ticket owner and recent messages
  A->>L: Embed customer question
  A->>Q: Vector search with metadata filter
  Q-->>A: Ranked chunks and evidence payload
  A->>L: Structured response + bounded tool definitions
  L-->>A: Tool call or validated result
  A->>P: Validate tool access; save actions and response
  A-->>O: Classification, evidence, decision, response
```

## Persistence and boundaries

PostgreSQL tables include users, web sessions, customers, tickets, messages, orders, subscriptions, knowledge documents/chunks, tool executions, escalations, internal notes, return requests, refund requests, and agent settings. Embedding vectors are not stored in PostgreSQL. Qdrant stores vectors and retrieval payload; PostgreSQL stores stable point IDs and document metadata.

The one-time SQLite importer preserves the existing MVP's demo records. It does not delete or modify the source database and refuses to duplicate into a target that already contains customers. OpenAI and Qdrant are external integration boundaries; mock AI and SQLite are used only for tests.
