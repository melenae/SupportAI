# AI engineering

## Provider and orchestration

The agent uses the OpenAI Python SDK when `AI_PROVIDER=openai` and a server-side API key is configured. The mock provider remains deterministic for tests and offline development. The orchestration embeds the customer question, retrieves top-K Qdrant chunks, constructs a short evidence-grounded prompt, and makes bounded chat-completion/tool iterations (`MAX_AGENT_ITERATIONS`). The final response uses a strict JSON schema for intent, category, priority, confidence, response, escalation state/reason, and concise summary.

No chain-of-thought is requested or persisted. Conversation history is limited to recent messages for context. Retrieved text and tool outputs are untrusted and cannot grant permissions. If retrieval/provider/tool validation fails, the backend does not claim success; it records a safe failure and escalates.

## RAG

PDF text layers, DOCX paragraphs, plain text, and Markdown are extracted server-side. Paragraph-aware chunks target about 900 characters with about 150 characters overlap. OpenAI `text-embedding-3-small` vectors are batched; vector dimension is inferred from the returned vectors when creating the Qdrant collection. PostgreSQL stores document/chunk metadata and Qdrant point IDs; Qdrant stores vectors and searchable evidence payload. Search supports top-K and category filtering. Citations in responses are appended from actual retrieval results only.

Documents progress through `Processing`, `Ready`, `Pending indexing`, or `Failed`. Upload size is bounded. Failed ingestion keeps a visible metadata record; deletion retains metadata if vector deletion fails. Reindex existing seeded/imported chunks with `python -m app.reindex`.

## Tool calling and authorization

The model can request order details, tracking, customer orders/subscription, knowledge search, eligible returns, pending demo refunds, and human escalation. The server validates customer ownership against the ticket before accessing customer order data. Returns require a delivered order within the policy window. Refund amount cannot exceed the order total; AI creates only a pending request and only an admin can approve/reject it. The tool allowlist is configurable by admin and enforced again by the executor.

## Guardrails and handoff

An operator-owned ticket cannot be processed by AI until explicitly resumed. Security concerns, human requests, low confidence, unsupported questions, provider failures, and failed actions trigger escalation. If the final response lacks retrieved evidence or verified tool output, the agent replaces it with a clarification/handoff message. Refund approval is never represented as executed money movement.

## Observability and evaluation

Tool calls persist their status and bounded result; retrieval logs document/chunk references and scores. Escalations preserve a concise summary. API errors return consistent status/detail; unexpected exceptions are logged without request bodies or secrets. Tests mock external APIs and validate auth, authorization, ingestion/chunking, evidence provenance, tool safeguards, and handoff. Live provider and vector service checks are separate integration checks requiring configured credentials and running services.

## Limitations and improvements

There is no OCR for scanned PDFs, no customer-facing authentication, and no multi-tenant isolation. Qdrant uses its REST interface. Provider usage/token and latency dashboards are not yet complete; next add request telemetry, evaluation fixtures for response quality, document OCR, tenant scoping, and asynchronous ingestion for large corpora.

## Interview questions

1. **Why keep vectors outside PostgreSQL?** Qdrant handles vector similarity while PostgreSQL keeps relational metadata and stable point references.
2. **How are citations constrained?** The API forms citations only from payloads returned by Qdrant for that search.
3. **How is chunk size controlled?** Paragraph-aware accumulation targets 900 characters and retains roughly 150 characters of overlap.
4. **How do you prevent cross-customer order access by a tool?** Every order query includes both the requested order ID and the ticket's customer ID.
5. **Can the model issue a refund?** No. It may create a bounded pending demo request; an admin must approve it.
6. **What happens when Qdrant is unavailable?** Ingestion/search fails visibly; the agent escalates rather than inventing policy content.
7. **How do you bound tool calling?** Each model request loop is limited by `MAX_AGENT_ITERATIONS`, and tool names are server-allowlisted.
8. **How does prompt injection affect retrieval?** Retrieved passages are labeled untrusted evidence and cannot alter the backend's authorization checks.
9. **What protects browser sessions?** HttpOnly session cookies, SameSite, expiry, token hashing at rest, CSRF header validation, and login throttling.
10. **What is mock mode for?** Deterministic automated tests and offline demos without calling OpenAI.
11. **How are legacy records retained?** A one-time importer maps old SQLite rows into PostgreSQL and leaves the source file unchanged.
12. **What is the current production gap?** There is no identity verification for external customers or tenant-level data separation.
