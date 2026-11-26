# API reference

Base path: `/api/v1`. Requests and responses use JSON. Unexpected server failures return `{ "error": "Internal server error", "message": "…" }`; validation failures use 422, missing records 404, and ownership conflict 409.

## Main routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service and DB mode |
| GET | `/dashboard` | Persisted ticket counts, categories, recent cases |
| GET/POST | `/tickets` | List/filter or create ticket |
| GET/PATCH | `/tickets/{id}` | Ticket details or status/priority/assignee/handling update |
| GET/POST | `/tickets/{id}/messages` | Conversation history or operator/customer message |
| POST | `/tickets/{id}/notes` | Add internal note |
| POST | `/tickets/{id}/take-over`, `/resume-ai`, `/escalate` | Handoff controls |
| POST | `/agent/process-ticket` | Run local agent against ticket |
| GET/PATCH | `/agent/config` | Read/update demo agent settings |
| GET/POST | `/knowledge/documents` | List or ingest pasted text |
| GET/DELETE | `/knowledge/documents/{id}` | Inspect chunks or delete document |
| POST | `/knowledge/search` | Search relevant local chunks |
| GET | `/customers`, `/customers/{id}`, `/customers/{id}/orders` | Customer records |
| GET | `/orders/{id}` | Order detail |
| POST | `/refunds` | Create pending demo refund |
| POST | `/refunds/{id}/approve`, `/reject` | Record operator decision |
| GET | `/analytics/overview` | Persisted analytics aggregates |

## Examples

Create ticket: `POST /api/v1/tickets` with `{ "customer_id":"c1", "subject":"Delivery update", "message":"Where is my order NT-2401?" }`.

Process a ticket: `POST /api/v1/agent/process-ticket` with `{ "ticket_id":"TKT-01042", "message":"Where is order NT-2401?" }`. Response includes intent, category, priority, confidence, response, sources, tools used, escalation flag/reason, and summary.

Search: `POST /api/v1/knowledge/search` with `{ "query":"return within 30 days", "top_k":5 }`.

Refund: `POST /api/v1/refunds` with `{ "order_id":"NT-2401", "amount":10, "reason":"Customer request" }`. The result is pending approval and marked `demo_only`.

## Validation and limitations

Ticket creation requires an existing `customer_id`, `subject`, and `message`. Knowledge ingestion requires a title, text, and a supported filename extension. Refund amount must be positive and no more than the order total. This is a compact MVP API: it does not currently provide generated OpenAPI schemas, auth, general pagination, or every endpoint in the original product specification.
