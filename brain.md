# brain.md — Revenue Analyzer

## Project requirements
Monthly revenue + optional product/channel/customer breakdowns in; growth (MoM/YoY), 3-month moving average, least-squares trend, seasonality, concentration (top share + HHI) out. CSV/JSON export, SVG bar chart.

## Current architecture
- `app.py` — stdlib-only HTTP server (same pattern as the other free-ai-apps).
- Engine module — pure logic (`parse_inputs`, `build`, `export_text`); no I/O, no secrets, no external deps.
- `index.html` — fully functional standalone page: all compute in client-side JS (mirror of the engine), localStorage persistence, CSV/JSON export, no CDN.
- `storage.py` + `data/items.json` — local saved results, capped at 100.
- `test_sim.py` (engine maths) + `test_live.py` (real HTTP) + Node client-JS harness.
revenue_engine.py: parse_inputs (consecutive YYYY-MM months, row caps), build (growth, MA3, trend, seasonality, concentration), export_text.

## Current state / progress
- Built, sim-tested, live-tested, client-JS verified. Private GitHub repo + Cloudflare Pages deploy: see final batch report (coordinator's tracker).
- Total in fixture is 1,881,000 (13 months). MoM from a zero month is None, not a crash. HHI flag is a labelled rule of thumb.

## Important decisions
- Dual-layer compute (server engine + client JS mirror) so the static Pages deploy works. Client JS verified against the engine by a Node harness (/tmp/verify_client.js).
- Security: all user-rendered output escaped; security headers on every response; 1 MB body cap; row caps on all lists; no secrets anywhere.
- Scores/thresholds are labelled as aids / rules of thumb, never as ratings or advice.
- Never break existing code: engine changes are verified by re-running test_sim.py + test_live.py in the same run.
