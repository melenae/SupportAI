# AI engineering implementation

## Current agent architecture

`POST /api/v1/agent/process-ticket` runs a deterministic local workflow. The workflow receives a ticket and message, applies intent/category/priority rules, retrieves local chunks by token overlap, checks order data when a matching order ID is present, selects a guarded return or escalation action, constructs a grounded response, persists the response and tool execution records, and returns a structured result.

## Structured result and classification

The result includes `intent`, `category`, `priority`, `confidence`, `response`, `sources`, `tools_used`, `escalation_required`, `escalation_reason`, `internal_summary`, and provider. Confidence is a fixed mock value, not a calibrated model score. Categories include order status, shipping, returns/refunds, payments, account access, product information, subscription, technical issue, and other.

## Retrieval pipeline

Seeded policy text and operator-pasted content are split on blank paragraphs, then accumulated toward a target near 900 characters with a retained 150-character overlap. Chunks and document metadata are stored in SQLite. Search uses simple token overlap and returns a score. The answer's source list is made from the actual returned chunks. This is a local lexical RAG demonstration, not embedding-based semantic retrieval.

## Tool calling and authorization

Current tools are deterministic backend branches for `get_order_details`, `get_tracking_status`, `search_knowledge_base`, `create_return_request`, and `escalate_to_human`. Each selected action writes a `tool_executions` row. The API enforces existence checks, delivered status for return creation, refund amount bounds, and human ownership checks. The current mock agent does not use OpenAI SDK function calling, a general tool registry, or model-directed tool iteration.

## Human-in-the-loop and guardrails

Explicit human requests, security language, unsupported content, and refund requests result in an escalation. Human ownership blocks the processing endpoint until an explicit resume. Refunds are records only, require approval/rejection routes, and cannot issue real money. Customer content is treated as data by deterministic matching; there is no live model prompt surface.

## Error handling and observability

The server validates request bodies and returns JSON errors with HTTP status codes. Unexpected errors are logged with route and message; sensitive credentials are not emitted. Tool status/result and escalation evidence are persisted. There is no correlation ID, provider usage, token count, latency telemetry, or rate-limit retry mechanism yet.

## Evaluation

The test suite uses isolated SQLite databases and repeatable inputs. It checks grounded source selection, order-tool use, human escalation, tool persistence, refund approval, and ownership guards. It does not score response quality against a production benchmark.

## Cost, latency, limitations, and next steps

Mock mode has no external model cost and runs locally. Precision is limited by keyword classification and lexical retrieval. Next steps are an OpenAI SDK provider with structured outputs/tool calls, Qdrant embeddings, extraction of PDF/DOCX, stronger identity/authorization, calibrated confidence, and latency/cost observability.

## Interview questions

1. **Why separate retrieval from answer citations?** The source array is formed from actual search results so the model cannot cite a document it never saw.
2. **What is the current embedding model?** None; retrieval is lexical today. `text-embedding-3-small` is a planned provider setting only.
3. **How are returns validated?** The referenced order must exist and be delivered before a return record is inserted.
4. **How are refunds made safe?** The demo only creates a pending row, bounds amount by the order total, and requires an operator approval route; there is no payment integration.
5. **How does takeover work?** It changes the ticket handling owner to human; processing returns 409 until explicit resume.
6. **How are unsupported questions treated?** The agent says it lacks verified information and escalates rather than generating a guessed policy answer.
7. **Where is conversation context stored?** Messages persist by ticket and are returned with ticket detail; the current rules use the latest message.
8. **How does chunking work?** Paragraphs are combined toward 900 characters with about 150 characters of retained overlap.
9. **What is the agent iteration bound?** The current deterministic agent has no model tool loop; the configured max iterations is a future integration setting.
10. **How is behavior evaluated?** Node's built-in test runner exercises isolated API workflows without a key or external service.
11. **What is the biggest production gap?** Authentication/tenant isolation and a real provider/vector database integration are absent.
12. **How are failures visible?** API failures return JSON status/error; tool executions have status/result rows and escalations have their own records.
