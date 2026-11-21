# Revenue Analyzer

Built by [VisionQuantech](https://visionquantech.com) — AI agents, apps & tools for small businesses.

Monthly revenue in — growth, concentration, seasonality and trend out.

> No secrets, no external requests, no paid service. Stdlib-only Python server for local runs; the page itself computes everything in the browser, so it also works as a static page.

## Quick start

```bash
python3 app.py            # serves on http://localhost:8000
PORT=9001 python3 app.py  # custom port
```

Open http://localhost:8000, fill in your numbers, and calculate. Or open `index.html` directly from any static host — all compute runs in client-side JavaScript, inputs persist in `localStorage`, and CSV/JSON export downloads locally. Nothing you enter is sent anywhere.

## Inputs

| Field | Format | Notes |
|---|---|---|
| `months` | `[{month: "YYYY-MM", revenue: number}]` | Required, non-empty, consecutive months, max 120 rows |
| `by_product` | `[{product, revenue}]` | Optional, max 200 rows |
| `by_channel` | `[{channel, revenue}]` | Optional, max 200 rows |
| `by_customer` | `[{customer, revenue}]` | Optional, max 200 rows |

## Outputs

Total and average monthly revenue; best/worst month; month-on-month growth; year-on-year growth (month vs same month last year); 3-month moving average; least-squares trend slope with rising/flat/falling; seasonality (average revenue per calendar month, peak and trough); concentration per breakdown — top share, Herfindahl-Hirschman Index (HHI) and flag.

## Rules used

- MoM % = (this month − last month) ÷ last month × 100. YoY % compares a month with the same month a year earlier; it is `n/a` when the previous month's revenue is 0.
- HHI = sum of squared percentage shares (0–10000). Flags use the common rule of thumb: below 1500 not concentrated, 1500–2500 moderate, above 2500 highly concentrated.
- Trend slope is a least-squares fit on monthly revenue; "rising"/"falling" means the slope exceeds 0.5% of average monthly revenue.

## Design generations

Applied the Main Researcher System method (Divergence → Convergence → Validation; Sourced track where tests exist, Heilmeier gate where no benchmark exists). Three generations, no gut-feel picks:

- **Generation 1 — server-only compute (Design Thinking prototype + Scientific Method test).** `revenue_engine.py` + `/api/calc`, JSON textarea input, results saved to `data/items.json`. Sourced-track verdict: maths verified by sim tests (38 checks), but the app is dead when served as a static page — Cloudflare Pages has no Python — so it failed the Stage-Gate for live deployment.
- **Generation 2 — dual-layer compute (TRIZ Segmentation + Lean Startup pivot).** The same formulae were implemented a second time in client-side JavaScript (`index.html`), with localStorage input persistence and CSV/JSON export. Sourced-track verdict: a Node harness runs the page's own script against the sim fixtures and checks the numbers match the engine exactly (total 1,881,000; MoM +10%; YoY +100%; HHI > 2500). The app now works fully standalone.
- **Generation 3 — hardening and validation (Stage-Gate + production-readiness audit).** Security headers on every response, all user-rendered output escaped, 1 MB body cap, row caps, SVG bar chart (no CDN), and the HHI flag explicitly labelled a rule of thumb. Heilmeier gate: the tool states what it is not — it describes past revenue, it does not forecast or advise.

## Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser (static page)"]
        UI["index.html form + SVG chart"]
        JS["Client JS compute"]
        LS["localStorage inputs"]
    end
    subgraph Local["Local run (optional)"]
        PY["app.py stdlib server"]
        EN["revenue_engine.py"]
        ST["storage.py → data/items.json"]
    end
    UI --> JS
    JS --> LS
    UI -. "POST /api/calc (local only)" .-> PY
    PY --> EN
    PY --> ST
```

## Production-readiness snapshot

| Domain | Status | Evidence |
|---|---|---|
| Functionality | PASS | sim + live tests (see below); client JS verified against the engine in Node |
| Security | PASS | No secrets; no external deps/CDN; all user-rendered output escaped; security headers on every response (`_headers` for the static deploy too); 1 MB body cap; row caps |
| Validation | PASS | Strict input validation in engine and client; bad input returns 400, never a crash |
| Data integrity | PASS | Pure functions over user inputs; saved results capped at 100, newest last |
| Testing | PASS | `test_sim.py` (real maths) + `test_live.py` (real HTTP) + Node client-JS harness |
| Deployment | PASS | Static `index.html` deploys to Cloudflare Pages; `app.py` is the optional local server |
| Cost | PASS | ₹0 — stdlib only, no paid service |

## Files

- `app.py` — stdlib-only HTTP server (`GET /`, `/api/status`, `/api/items`, `/api/item/<id>`, `/api/export/<id>`, `POST /api/calc`, `/api/save`, `/api/delete`)
- `revenue_engine.py` — pure logic: `parse_inputs`, `build`, `export_text`
- `index.html` — fully functional standalone page (client-side compute, localStorage, CSV/JSON export)
- `storage.py` — local JSON storage under `data/`
- `test_sim.py`, `test_live.py` — tests (see below)
- `brain.md` — project memory (requirements, architecture, decisions)

## Tests

```bash
python3 test_sim.py   # engine maths, no server
python3 test_live.py  # boots app.py, exercises the real HTTP endpoints
node /tmp/verify_client.js  # client-side JS vs engine (batch harness, run from the batch root)
```

All figures come only from the numbers you enter. Scores and thresholds are labelled as aids / rules of thumb, never as ratings or advice.