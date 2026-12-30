# MITS V7.2 — Local AI Agent

## Added
- Added a dedicated Local Agent chat tab in the desktop dashboard.
- Added a built-in Arabic offline knowledge/reasoning layer that does not call any external service.
- Added local context access for MT5 connection state, account type, Balance, Equity, drawdown, MITS-owned positions, and latest saved analysis.
- Added SQLite conversation history with a clear-history action.
- Added optional Ollama integration restricted to localhost / loopback; if the local model is unavailable, responses fall back to the built-in offline engine.
- Added explicit UI disclosure of offline limitations and no execution authority from chat.

## Validation
- Python compilation passed for the application, local agent, and bootstrap.
- Automated test suite: 17 passed.
- Offline-mode test blocks all HTTP calls and confirms knowledge answers work without network access.
- Ollama endpoint validation rejects non-loopback endpoints.
- No live MT5 terminal, broker account, or local Ollama model was available for end-to-end testing in this environment.
