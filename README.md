# PINAKA — NSE High-Conviction Stock Screener

5 technical screeners for NSE-listed stocks with multi-screener High Conviction confluence, Wilder ATR (14) volatility metrics, interactive in-app charts, Dhan TradingCharts integration, and automated daily GitHub Actions EOD scans.

---

## Screeners

| # | Name | Timeframe | Mkt Cap | Key Filters |
|---|------|-----------|---------|-------------|
| 1 | **Breakout Daily** | 1D | ≥ ₹25B | Price > SMA 10/20/50, Positive Day, Rel Vol ≥ 1.0 (`0.98` tol), RSI 14 > 55 |
| 2 | **Breakout Weekly** | 1W | ≥ ₹25B | Price > SMA 10/20/50 (weekly), Positive Weekly Chg, Weekly RSI 14 > 55 |
| 3 | **Trading Scanner** | 1D | ≥ ₹20B | Close > EMA 20, EMA 10 > EMA 20, Day Surge > 2%, Vol Chg > 0%, RSI 14 > 55, within 20% of 52W High |
| 4 | **MT Investing** | 1W | ≥ ₹20B | Close > EMA 10W, EMA 10W > EMA 20W, Weekly Surge > 2%, Weekly RSI 14 > 50, within 20% of 52W High |
| 5 | **Retest Bounce** | 1D | ≥ ₹20B | Close > SMA 50, EMA 10 > EMA 20, within 25% of 52W High, RSI 14 `48–70`, recent 3-day retest of Breakout Level (`[-45:-10]`) or `EMA20`/`SMA20` + strong green candle (upper 40% of range) + `Close > prev High` or volume confirmation |

- **High Conviction Radar:** Cross-references all 5 screeners and ranks multi-strategy matches (`5/5` → `4/5` → `3/5` → `2/5`).
- **Retest Bounce Extras:** Labels each hit (`Breakout + MA`, `Breakout Retest`, `EMA20 Bounce`, or `SMA20 Bounce`) with `Support (₹)` and `Stop Risk %` (distance to the 3-day swing low).

---

## Key Features

- **Wilder ATR (14) & ATR %:** Displayed as a sortable column across High Conviction and all 5 screeners (hover tooltip shows `ATR 14` in `₹` and `1.5× ATR` stop level), exported in CSVs, and shown in the chart modal legend for Daily/Weekly/Monthly views.
- **TradingView | TradingCharts Platform Switcher:** Synced toggle in both the top header and chart modal header (persisted in `localStorage` as `pinaka_chart_platform`) that controls both **in-screen modal view** and **external `↗` links**:
  - **TradingView:** Renders self-hosted **TradingView Lightweight Charts** (`static/js/lightweight-charts.js`, fed by `/api/chart/<symbol>?tf=D|W|M`) with Candlesticks, Volume, SMA 10/20/50, RSI 14, and ATR 14 legend (avoids TradingView widget's NSE licensing block). `Open TV ↗` launches `in.tradingview.com`.
  - **TradingCharts:** Embeds Dhan's **TradingCharts** portal (`tradingcharts.co`) directly inside the modal iframe using exact `NSEE<securityId>:<SYMBOL>` deep links resolved lazily from `symbolmaster.tradingcharts.co/symbolmaster.gz`.
- **Keyboard & Table UX:** Arrow keys (`◀`/`▶`) and `Esc` navigate/close the chart modal; sortable columns, Sector Momentum filter bar, Dark/Light theme toggle, 1-click ticker copy, and **Consolidated CSV Export** (all 5 screeners with Confluence, ATR 14, ATR %, Setup Details, and TradingView links).
- **Resilient Live Scanning:** Streams batch progress to the UI, auto-syncs with running or completed scans on page load/refresh (`syncScanStateOnLoad`), handles unhandled errors cleanly, and auto-recovers stale scans (`> 180s` without progress, or via `POST /start-scan?force=1`).

---

## Automated Daily EOD Scan (GitHub Actions)

Workflow: [`.github/workflows/daily_scan.yml`](.github/workflows/daily_scan.yml) + [`run_scheduled_scan.py`](run_scheduled_scan.py)

- Runs automatically **Mon–Fri** at:
  - **`4:17 PM IST`** (`10:47 UTC`) — post-close Yahoo Finance EOD scan.
  - **`6:17 PM IST`** (`12:47 UTC`) — post-Bhavcopy EOD scan + safe `mcap_cache.json` check (`--refresh-mcap`).
- Also supports manual **Run workflow** (`workflow_dispatch`, with optional `refresh_mcap` input) under **GitHub → Actions → Scheduled EOD Screener Scan**.
- Saves results (with IST timestamps) to `latest_results.json` and commits/pushes to `main` via GitHub's built-in `GITHUB_TOKEN`.
- On startup, [`app.py`](app.py) loads `latest_results.json` directly into memory so Render renders all 5 screeners in **`< 1 second`** while keeping the manual **Run Screeners** button available for ad-hoc scans.
- **Safe `mcap_cache.json` auto-update:** Only runs from NSE's official daily PR report (never falls back to Yahoo on NSE failure), requires `≥ 2,500` securities, and only writes/commits when **symbols are added/removed or share counts change** (skipping daily price-only drift).

> **Local Git tip:** Because GitHub Actions commits `latest_results.json` (and changed `mcap_cache.json`) to `main`, run `git pull` before editing/pushing locally.

---

## Current Data Files & Universe

| File | Purpose | Current Coverage |
|------|---------|------------------|
| `mcap_cache.json` | Official NSE Market Cap & share-count cache (`EQ`, `BE`, `SM`, `BZ`, `RR`, `IV` from `CM-BHAVCOPY-PR-ZIP`) | **3,158** NSE securities (**1,379** active scan universe `≥ ₹15B`), last updated `2026-12-19` |
| `sectors.json` | Ticker → Sector mapping used by tables, CSV export, and Sector Momentum bar (`build_sectors.py`) | **1,640** mapped symbols across **18** sectors (unmapped default to `Diversified & Conglomerates`) |
| `latest_results.json` | Precomputed EOD scan payload written by GitHub Actions and loaded on startup | Generated on `main` by the scheduled workflow (`s1`–`s5` + `ATR 14` + IST timestamp) |

- **Live Market Cap Calculation:** `cached_shares * latest_close` computed during every scan.
- **Data Pipeline:** 2-year daily OHLCV via `yfinance` (`auto_adjust=True`), latest missing candles patched from NSE daily Bhavcopy via `jugaad-data` (`EQ`, `BE`, `SM`, `BZ`), pure `pandas`/`numpy` Wilder indicators (`RSI 14`, `ATR 14`, `W-FRI` weekly resample, `365D` rolling `52W High`, shifted `10D` `Rel_Vol`).

---

## API Endpoints

| Route | Method | Description |
|-------|--------|-------------|
| `/` | `GET` | Main PINAKA web dashboard |
| `/start-scan` | `POST` | Starts a background scan (re-attaches if running; `?force=1` restarts) |
| `/progress` | `GET` | Returns scan status, progress, elapsed time, and results (`s1`–`s5`) |
| `/api/chart/<symbol>?tf=D\|W\|M` | `GET` | Returns OHLCV, Volume, SMA 10/20/50, RSI 14, and ATR 14 for Lightweight Charts |
| `/open/tradingcharts/<symbol>` | `GET` | Resolves `NSEE<securityId>:<SYMBOL>` and redirects (`302`) to `tradingcharts.co` |

---

## Deploy to Render (free, runs 24/7)

### Step 1 — Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USERNAME/signal-screener.git
git branch -M main
git push -u origin main
```

### Step 2 — Deploy on Render

1. Go to [render.com](https://render.com) and sign up (free)
2. Click **New → Web Service**
3. Connect your GitHub account and select `signal-screener`
4. Render will auto-detect `render.yaml` (`Python 3.11.0`, `gunicorn app:app --bind 0.0.0.0:$PORT --timeout 300 --workers 1`) — click **Deploy**
5. Wait ~3 minutes for the first deploy

> **Note:** Free tier sleeps after 15 min of inactivity. First load after sleep takes ~30 seconds, then loads the latest scheduled scan from `latest_results.json` immediately.

---

## Run Locally

```bash
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000` in your browser.

### Maintenance Scripts

- Refresh `mcap_cache.json` manually from the latest official NSE daily PR Market Cap report:
  ```bash
  python build_cache.py --refresh
  ```
- Regenerate `sectors.json` after major universe additions:
  ```bash
  python build_sectors.py
  ```
- Run the headless scheduled scan locally:
  ```bash
  python run_scheduled_scan.py --refresh-mcap
  ```
