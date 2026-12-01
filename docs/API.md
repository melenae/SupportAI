# API

Base URL: `/api/v1`. JSON requests/responses except multipart knowledge-document upload. FastAPI serves generated OpenAPI at `/docs` and `/openapi.json`. All API operations require a valid operator/admin session except `GET /health` and `POST /auth/login`.

## Authentication

- `POST /auth/login` — `{ "email":"operator@example.com", "password":"…" }`; returns user and CSRF token, sets HttpOnly session cookie.
- `GET /auth/me` — returns current user and CSRF token.
- `POST /auth/logout` — revokes session; requires matching `X-CSRF-Token`.
- Unsafe methods require the CSRF cookie/header pair. Anonymous requests return 401; disallowed role returns 403.

## Tickets and agent

- `GET/POST /tickets` — filter with `status`, `category`, `priority`, `handling`, `assignee`; pagination via `limit` and `offset`. Create body: `{ "customer_id":"c1", "subject":"Delivery", "message":"Where is order NT-2401?" }`.
- `GET/PATCH /tickets/{id}` — retrieve context or change status, priority, assignee.
- `GET/POST /tickets/{id}/messages`; `POST /tickets/{id}/notes`.
- `POST /tickets/{id}/take-over`, `/resume-ai`, `/escalate`.
- `POST /agent/chat` or `/agent/process-ticket` with `{ "ticket_id":"TKT-01042", "message":"…" }`; returns structured classification, response, retrieved sources, tools, and escalation decision.
- `GET/PATCH /agent/config` — read workspace configuration; admin-only changes.

## Knowledge

- `GET /knowledge/documents`; `GET/DELETE /knowledge/documents/{id}`.
- `POST /knowledge/documents` — multipart fields `file` (PDF/DOCX/TXT/Markdown), optional `title`, optional `category`; admin only. 413 indicates upload too large, 415 unsupported extension, 422 extraction failure, 503 unavailable OpenAI/Qdrant.
- `POST /knowledge/search` — `{ "query":"return window", "top_k":5, "category":"Returns" }`; returns Qdrant payloads with similarity scores.

## Customer, orders, refunds, analytics, users

- `GET /customers`, `/customers/{id}`, `/customers/{id}/orders`; `GET /orders/{id}`.
- `POST /refunds` — create pending demo request; amount must be positive and no greater than order total.
- `POST /refunds/{id}/approve` or `/reject` — admin only; one decision per pending request.
- `GET /analytics/overview`, `/tickets`, `/ai-performance`, `/tool-usage` — current persisted aggregates.
- `GET/POST /users` — admin only; new account requires email, name, role (`operator` or `admin`) and a 14-character minimum password.
- `GET /health` — public status for API and PostgreSQL.

Errors use HTTP status codes and FastAPI validation details; unexpected failures return a generic JSON message without leaking stack traces or secret values. Session expiry returns 401 and invalid CSRF returns 403.
