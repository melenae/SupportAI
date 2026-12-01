# Testing

Run from the project root in PowerShell:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
```

Pytest config uses an isolated SQLite database and deterministic mock AI. Coverage includes login/logout, session cookies, CSRF, role restrictions, admin account creation, cross-origin rejection, ticket creation/detail/messages, takeover/resume, customer scoping, refund bounds and approval, config validation/tool allowlists, chunk overlap, text/DOCX extraction, vector-filter calls, citations, health, and dashboard counts.

The suite makes no OpenAI, Qdrant, payment, or PostgreSQL calls. PostgreSQL migrations and SQLite import have been smoke-tested using temporary SQLite targets. Live PostgreSQL/Qdrant integration and real OpenAI embeddings require a running Docker daemon and network access; Docker Desktop was unavailable during implementation. Scanned-image OCR and load/concurrency tests are not covered.
