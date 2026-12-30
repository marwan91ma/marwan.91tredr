# MITS V7.3 — Change Log

## New capabilities
- Added WhatsApp Business Cloud API tab with secure Access Token storage via keyring.
- Added Phone Number ID, international recipient, Graph API version, approved template name and language configuration.
- Added WhatsApp connection check, template send test, custom template-backed message, manual PnL report, notification mirroring and periodic reports.
- Added local OHLC market analysis on completed MT5 candles with a local CSV cache.
- Added EMA20/50, ATR14, RSI14, confirmed pivots, simplified BOS, potential liquidity sweep, three-candle FVG and support/resistance outputs.
- Added System Doctor checks for Python dependencies, Python syntax, MT5, engine, risk latch, Ollama, SQLite and recent logs.
- Added safe MT5 reconnect attempt only when trading is stopped.
- Added optional account-specific Daily PnL Governor. Zero values disable limits; configured limits block new entries and scale-ins for the rest of the local day, without closing existing positions.
- Connected agent tools for local market analysis, diagnostics, safe repair, PnL reporting, WhatsApp report sending, and confirmed start/stop requests for the existing MITS engine.

## Security and execution boundaries
- Cloud interpretation of locally computed market data is opt-in in the Agent UI. When enabled, the report is sent to the active configured provider.
- Agent does not directly send MT5 orders and cannot bypass the existing Risk Governor or Execution Gateway.
- Source-code repair is not autonomous. System Doctor does not rewrite or patch source files.
- WhatsApp messages are outbound only; inbound webhook support is not included.

## Verification
- Added tests for local market analysis, cache fallback, closed-candle selection, System Doctor repair boundaries, daily PnL reporting, WhatsApp API payload creation, and Daily PnL Governor thresholds/persistence.
- `py_compile` and pytest are run before release. WhatsApp HTTP uses mocks in tests; real Meta and broker connections are not available in the build environment.
