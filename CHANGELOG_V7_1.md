# MITS V7.1 — Change Log

## Applied in this build
- Removed the environment-variable gate that prevented automatic trading.
- Removed the separate LIVE-account execution block; account mode is detected from MT5.
- Corrected MT5 account mode mapping: DEMO=0, CONTEST=1, REAL=2.
- Added account-wide 50% Equity drawdown governor with persisted High-Water Mark and persistent halt latch.
- On threshold breach, the governor cancels pending EA orders, attempts to close EA positions across symbols, stops strategy cycles, and blocks restart until manual reset.
- Added a manual reset action behind a confirmation dialog.
- Added dedicated AI Providers, Telegram, and Capital Protection tabs.
- Added 18 configurable AI provider slots, each with model ID, API key, endpoint, official key portal, and test/activate action.
- Added native adapters for OpenAI-compatible APIs, Gemini, and Anthropic Messages.
- Added manual market analysis button that explicitly bypasses order execution.
- API keys and Telegram credentials are stored using keyring; model and endpoint preferences are stored separately.
- Added visible account type and account drawdown status indicators.
- Added keyring to bootstrap dependency verification.

## Verified
- Python compilation: passed.
- Automated tests: 9 passed.
- Mocked runtime smoke tests: account-mode mapping, persistent 50% guard, manual reset, secure-store adapter, and API test protocol paths passed.

## Not verified
- No real MT5 terminal or broker account was connected in this build environment.
- No live/demo order was sent.
- No UI end-to-end test was possible against a running Windows desktop/MT5 terminal.
- The eight-symbol multi-market engine is not yet fully wired: this build still has single-symbol assumptions in parts of the original analysis/execution code.
- The original backtest engine still requires replacement and quantitative revalidation before claiming a trading edge.
