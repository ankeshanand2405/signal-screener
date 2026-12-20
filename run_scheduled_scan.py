"""
run_scheduled_scan.py - Headless EOD scan runner for GitHub Actions (or local cron).

- Optionally refreshes `mcap_cache.json` from NSE's official daily PR report
  ONLY when `--refresh-mcap` is passed AND symbols/share counts actually changed.
  Never falls back to Yahoo Finance on NSE failure so a good cache is never overwritten.
- Reuses `app.run_scan()` directly so all 5 screeners, ATR 14, and sectors stay
  100% identical to the web app.
- Saves results to `latest_results.json` for instant <1s loading on Render.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
MCAP_FILE = os.path.join(ROOT_DIR, "mcap_cache.json")
RESULTS_FILE = os.path.join(ROOT_DIR, "latest_results.json")
MIN_VALID_NSE_STOCKS = 2500


def json_default(obj):
    if hasattr(obj, "item"):
        return obj.item()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def maybe_refresh_mcap_cache():
    """Refresh mcap_cache.json only if official NSE PR succeeds AND symbols/shares changed."""
    import build_cache

    print("Checking official NSE Market Cap report for symbol/share changes...")
    try:
        new_stocks, source_label = build_cache.fetch_nse_official_mcap()
    except Exception as e:
        print(f"Skipping mcap_cache update: NSE PR report unavailable ({e}). Keeping existing cache.")
        return False

    if not new_stocks or len(new_stocks) < MIN_VALID_NSE_STOCKS:
        count = len(new_stocks) if new_stocks else 0
        print(f"Skipping mcap_cache update: expected >= {MIN_VALID_NSE_STOCKS} stocks, got {count}.")
        return False

    old_stocks = {}
    if os.path.exists(MCAP_FILE):
        try:
            with open(MCAP_FILE, "r", encoding="utf-8") as f:
                old_stocks = json.load(f).get("stocks", {})
        except Exception as e:
            print(f"Warning: could not read existing {MCAP_FILE} ({e}); proceeding to save fresh cache.")

    added = sorted(set(new_stocks) - set(old_stocks))
    removed = sorted(set(old_stocks) - set(new_stocks))
    shares_changed = sorted(
        s for s in (set(new_stocks) & set(old_stocks))
        if old_stocks[s].get("shares") != new_stocks[s].get("shares")
    )

    if not added and not removed and not shares_changed:
        print(f"mcap_cache.json unchanged from {source_label} (0 symbol or share-count changes). Skipping write.")
        return False

    print(
        f"Changes detected in {source_label}: "
        f"+{len(added)} added, -{len(removed)} removed, {len(shares_changed)} share-count updates."
    )
    if added:
        print("  Added sample:", added[:10])
    if removed:
        print("  Removed sample:", removed[:10])
    if shares_changed:
        print("  Shares changed sample:", shares_changed[:10])

    build_cache.save_cache(new_stocks)
    return True


def reload_app_mcap(app_module):
    if os.path.exists(MCAP_FILE):
        with open(MCAP_FILE, "r", encoding="utf-8") as f:
            app_module.MCAP_CACHE = json.load(f).get("stocks", {})
        print(f"Reloaded MCAP_CACHE with {len(app_module.MCAP_CACHE)} stocks.")


def main():
    parser = argparse.ArgumentParser(description="Run PINAKA scheduled EOD scan.")
    parser.add_argument(
        "--refresh-mcap",
        action="store_true",
        help="Refresh mcap_cache.json from official NSE PR report if symbols/shares changed."
    )
    args = parser.parse_args()

    os.chdir(ROOT_DIR)
    t0 = time.time()

    mcap_updated = False
    if args.refresh_mcap:
        mcap_updated = maybe_refresh_mcap_cache()

    import app
    if mcap_updated:
        reload_app_mcap(app)

    app.current_scan_id += 1
    scan_id = app.current_scan_id
    app.run_scan(scan_id)

    state = app.progress_data
    status = state.get("status")
    results = state.get("results") or {}
    counts = {k: len(results.get(k) or []) for k in ["s1", "s2", "s3", "s4", "s5"]}
    total_hits = sum(counts.values())
    elapsed = round(time.time() - t0, 1)

    print(f"Scan status: {status} | Elapsed: {elapsed}s | Counts: {counts} (total={total_hits})")

    if status != "done" or total_hits == 0:
        print("Not overwriting latest_results.json because scan did not produce valid results.")
        return 1

    ist_now = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    results["timestamp"] = ist_now
    results["elapsed_seconds"] = state.get("elapsed", elapsed)
    results["source"] = "github-actions"

    payload = {
        "status": "done",
        "done": state.get("done", 0),
        "total": state.get("total", 0),
        "elapsed": state.get("elapsed", elapsed),
        "message": f"Scheduled EOD scan completed in {state.get('elapsed', elapsed)}s.",
        "updated_at_ist": ist_now,
        "results": results,
    }

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=json_default)

    print(f"Saved {RESULTS_FILE} ({ist_now}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
