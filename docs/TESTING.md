# Testing

Run `npm test` with Node.js 22 or newer. The suite launches an isolated server process against a temporary SQLite database under `backend/`, then removes the test directory.

Coverage includes health, seed counts, filtered list/detail, 404/422 validation, ticket creation/message persistence, takeover/resume guard, seeded document count, retrieval score, document ingestion and format validation, citation provenance, human escalation, order lookup/tool records, pending refund, refund bounds and approval, analytics aggregates, config validation, and internal note persistence.

The tests require no API key, network, PostgreSQL, Qdrant, or payment provider. The suite does not test live OpenAI, vector search, PDF/DOCX extraction, authentication/authorization by user role, concurrent load, or browser automation. Current implementation count: 27 behavioral tests.
