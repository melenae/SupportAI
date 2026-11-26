# Features and workflows

## Modules

- **Overview:** ticket counts, status and category breakdowns, recent conversations, and resolution metrics from SQLite. The weekly bar chart is explicitly illustrative rather than historical analytics.
- **Inbox:** searchable tickets, status/category/priority/handling filters, conversation history, customer context, source chunks, tool execution logs, internal notes, status changes, manual replies, takeover, and resume.
- **Knowledge Base:** seeded policy docs, content search, pasted-text ingestion, chunk listing, and delete.
- **Customers:** seeded customer profiles and recent orders.
- **Analytics:** persisted categories, resolutions by handler, escalations, and tool execution totals/failures.
- **Settings:** mock/provider label, model label, confidence threshold, top-K, and auto-response preference.

## Roles

The demo has a single implicit Support Operator and a mock AI Agent. Authentication and role enforcement are not implemented. Refund approval routes model the operator approval boundary but do not authenticate the caller.

## User journeys

1. Select a ticket, inspect history and retrieved sources, then send a reply or add an internal note.
2. Run the AI agent against the latest message; view classification, response, evidence, and tool logs.
3. Take over an AI-owned case; the API rejects further agent processing until an explicit resume.
4. Search, ingest, inspect, or remove policy content.
5. Submit a demo refund request and approve/reject it as an operator.

## Business rules

- A missing ticket/customer/order returns a 404; incomplete ticket creation returns 422.
- Order facts come from the requested order record. A return is opened only for a delivered order. Refund amount must be positive and no greater than the order total.
- Refund requests remain `Pending approval` until the operator route changes their status. No external financial action occurs.
- Human requests and potential security incidents escalate. Unsupported questions escalate with an explicit limitation rather than an invented answer.
- An operator-owned ticket cannot be processed by AI until `resume-ai` is called.
- A source citation is constructed only from chunks returned by local search.

## Ticket lifecycle

Statuses are `Open`, `In Progress`, `Waiting for Customer`, `Escalated`, `Resolved`, and `Closed`. These statuses are editable through PATCH. Escalation stores a reason and concise summary. Takeover sets handling to human and assigns Support Operator. Resume returns handling to AI and status to Open.

## Agent workflow

The mock agent detects intent/category/priority with deterministic rules, searches local document chunks, looks up a referenced order, selects a guarded return flow, generates a response, and records sources, tool calls, or escalation. See [AI_ENGINEERING.md](AI_ENGINEERING.md) for boundaries.
