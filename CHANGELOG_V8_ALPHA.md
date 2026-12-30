# MITS V8 Alpha — Change Log

## Added
- Added a deterministic Arabic terminology dictionary for common economic-calendar titles; unknown provider titles remain unchanged and are never guessed.
- Preserved V7.3 Tkinter dashboard and appended Gold Intelligence and Quant Engine tabs.
- Added Arabic left-to-right animated news ticker at the bottom of the existing window.
- Added closed-candle XAUUSD log-return volatility, ATR14, approximate one-sigma move, percentile, reference sessions, previous period levels, and spread observations.
- Added local fair-value Ridge prototype with chronological validation and JSON persistence.
- Added local heuristic market-regime detector and three research-only strategy candidate detectors.
- Added SQLite news calendar, strict CSV/HTTPS JSON ingestion, deduplication, impact colors, Baghdad-time ticker rendering, and high-impact event entry guard.
- Added AI request cache and persistent daily/monthly quotas around selected AIEngine requests.
- Added trade-log statistics, bootstrap resampling, cost calculator and correlation analytics.
- Added offline OHLC CSV analysis.
- Changed Bootstrap to use dependency fingerprints and skip redundant installs.
- Restricted MT5 connection to DEMO accounts and made automated trading explicitly opt-in.
- Added offline CSV OHLC analysis and fixed prior-day calculation to exclude the newest potentially incomplete UTC day.

## Safety
- V8 Alpha refuses MT5 connections to non-DEMO accounts.
- Automated trading requires explicit `MITS_V8_ENABLE_DEMO_ORDERS=1` and a broker-confirmed DEMO account.
- News guard blocks new entries when the calendar is missing/stale or an applicable high-impact USD event is in its protection window; it does not automatically close open positions.

## Not yet complete
- Event-driven realistic backtester with full execution-cost model.
- Validated strategy edge and out-of-sample results.
- Multi-symbol execution orchestrator and portfolio risk governor.
- Built-in trusted news data provider and general-purpose translation for unknown event titles; common known titles use the local terminology dictionary.
- Full operational recovery testing and real MT5/Meta API integration tests.


## Alpha.2 verification
- Added deterministic Arabic local aliases for common calendar event titles; unknown titles remain unchanged.
- Latest test suite: 62 passing tests.


## Alpha.3 — GUI scrolling and fixed news ticker
- Reserved the ticker footer before packing the Notebook so it remains visible at the bottom across every tab.
- Made ticker text visible from the first frame and corrected its loop condition to recycle only after leaving the right edge.
- Added vertical scrollable shells to all six legacy tabs plus Gold Intelligence and Quant Engine.
- Added smooth wheel scrolling for Windows/Linux while preserving inner scrolling for Text/Listbox/Treeview widgets.
- Increased the advanced analysis workspace and improved initial guidance in technical, news, AI decision and positions panels.
- Added a local closed-M15-candle technical snapshot to populate the technical analysis panel when MT5 is connected; no AI call is used.
- Mirrored today's cached calendar events into the main News panel using low/medium/high colors.
- Validation: 67 pytest tests passed; Python compilation passed; GUI smoke passed at 1360×705 with an always-visible 38px ticker and a working page wheel-scroll event.


## Alpha.4 — Broadcast-style News Ticker
- Reworked the fixed bottom news ticker into a TV-news lower-third layout: dark information rail, red live indicator, red MITS news identity block, and gold separator.
- Preserved impact colors for each headline (blue/low, yellow/medium, red/high) and Baghdad event times.
- Kept the previously requested left-to-right motion direction.
- Added regression assertions for fixed ticker branding and motion.
- Validation: 67 pytest tests passed; Tkinter GUI smoke test passed under Xvfb at 1360x705.
