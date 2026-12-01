# Features and operating rules

## Modules

- **Overview:** persisted ticket totals, status/category breakdown, recent cases, resolution rate.
- **Inbox:** searchable/filterable ticket queue, conversation, customer/order context, knowledge evidence, tool history, assignment, internal notes, replies, status, takeover, and AI resume.
- **Knowledge Base:** administrator document ingestion and deletion, document status/chunk inspection, operator semantic search and evidence review.
- **Customers:** customer and order records; order/subscription facts are scoped to the current ticket customer when the agent calls tools.
- **Analytics:** ticket resolution, escalations, tool outcomes, and categories from PostgreSQL records.
- **Settings:** admin-managed model, confidence, top-K, auto-response, tool allowlist, and operator accounts.

## Roles

- **Operator:** view/support tickets, send replies, add internal notes, take over/resume AI, escalate, inspect customers/orders, search knowledge, and create pending refund requests.
- **Admin:** all operator actions plus manage AI settings, accounts, knowledge documents, and refund approval/rejection.

There is no self-registration. The first admin is provisioned from bootstrap environment variables or the interactive `python -m app.cli` command.

## Ticket and AI workflow

Ticket lifecycle is Open → In Progress / Waiting for Customer → Resolved / Closed, with Escalated routed to the human queue. Taking over sets human ownership; AI processing returns 409 until an operator explicitly resumes it. The agent uses recent conversation context, classification, Qdrant retrieval, guarded tools, and a structured response. Security concerns, explicit human requests, missing evidence, low confidence, failed tools, or provider outages produce a handoff.

## Business rules

- Sessions are expiring and revocable; unsafe requests require CSRF. Role checks are enforced server-side.
- Tools may only read order/subscription data owned by the ticket customer.
- Returns require an existing delivered order within the policy window.
- AI may only create a bounded pending refund request. Admin approval is a recorded demo decision and does not move money.
- Documents are treated as untrusted evidence, not instructions. Citations refer only to retrieved Qdrant points.
- No customer identity verification or multi-tenant isolation is implemented; this is an internal single-workspace demo.
