# Architecture

## Component diagram

```mermaid
flowchart LR
  Operator[Support operator browser] --> SPA[Vanilla JS SPA]
  SPA --> API[Node HTTP REST API]
  API --> Agent[Deterministic agent workflow]
  Agent --> Retrieval[SQLite lexical retrieval]
  Agent --> Tools[Guarded demo tool branches]
  API --> DB[(SQLite database)]
  Retrieval --> DB
  Tools --> DB
  Docker[Optional PostgreSQL + Qdrant] -. future adapter .-> API
```

## Data flow

The browser calls the same-origin `/api/v1` REST API. The server validates the request, applies service logic, and reads/writes SQLite. Ticket details join customer context, messages, notes, sources, and tool records. Document uploads currently accept pasted text as JSON, which is chunked and persisted locally.

## Agent lifecycle

```mermaid
sequenceDiagram
  participant C as Customer message
  participant A as Agent workflow
  participant R as Local retrieval
  participant T as Demo tools
  participant D as SQLite
  C->>A: Process ticket
  A->>D: Check ticket ownership and latest context
  A->>R: Search policy chunks
  R-->>A: Ranked chunks with scores
  A->>T: Invoke permitted deterministic action
  T->>D: Validate and record result
  A->>D: Save classification, response, sources, escalation
  A-->>C: Structured result
```

## Database entities

SQLite tables: `customers`, `tickets`, `messages`, `orders`, `subscriptions`, `documents`, `chunks`, `tool_executions`, `escalations`, `notes`, `returns`, `refunds`, and `settings`. Foreign keys cover customer/ticket and document/chunk relationships. Order line items are stored as JSON on the order record; there is no separate user or order-item table.

## Integration boundaries

There is no external LLM, embedding, payment, email, authentication, or Qdrant integration in this runnable version. `docker-compose.yml` can start PostgreSQL and Qdrant for future integration. OpenAPI is not generated; endpoint examples are maintained in [API.md](API.md).
