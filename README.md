# Market Signal Lab V3.1 — safer opening-bell paper testing

## Install over your existing V3 repository

1. Keep your existing GitHub repository and Streamlit deployment.
2. Copy `app.py`, `engine.py`, `runner.py`, `market_context.py`, `requirements.txt`, `README.md`, and `.github/workflows/morning-signals.yml` into the **repository root** preserving `.github/workflows/` exactly once.
3. **Do not overwrite your existing `data/predictions.csv` or `data/leaderboard.csv`.** Those are the existing historical records. The ZIP's `data/` folder is intentionally omitted.
4. Commit changes to `main`. Streamlit redeploys; GitHub Actions uses the new workflow.
5. In Actions, run `scan` manually to verify that outside the NYSE session or 09:20–09:29 ET it **skips safely**. A green workflow checkmark does not mean a prediction was produced.
6. On a trading morning, inspect `data/predictions.csv` and `data/overnight_context.csv` after the scheduled scan. Later run `evaluate` after 10:20 ET, or rely on scheduled evaluation attempts.

## Validation safeguards

- Checks the NYSE trading calendar, including holidays.
- Only generates signals from quotes with the latest observed premarket 5-minute bar timestamp before 09:25 ET and no more than 12 minutes old.
- Limits actual prediction creation to 09:20–09:29 ET; this allows some schedule delay but does **not** guarantee a 09:25 prediction. A run at 09:29 is **not** a 09:25 forecast.
- `--force` no longer bypasses market/time/freshness guards.
- Prevents duplicate scans per date.
- Evaluates against exact 09:30 and 09:35/09:45/10:00 regular-session 5-minute bar **open** prices. Missing bars remain pending.
- Scores only completed rows explicitly tagged `LIVE_PAPER`; previous Sunday test signals remain unscored.
- Overnight Asian-market and futures daily changes are displayed as **indicative context**, not verified live premarket observations. They are **not** incorporated into directional scores until a validated as-of data feed is available.

## Remaining limitations

- Yahoo Finance/yfinance intraday data may be delayed, missing, revised, or inaccurate. The timestamp on a 5-minute bar indicates the start of the bar, not the arrival time. A quote timestamp does not prove it was available when the scan ran.
- GitHub Actions cron can be delayed or missed, especially during high load. No predictions should be counted as 09:25 signals without checking the actual generation timestamp.
- The current signal formula is an unvalidated heuristic, not a probability model. No actual trades are placed.
- `overnight_context.csv` daily returns do not guarantee synchronized data or represent an actionable forecast.
- Trench.io prices, contracts, fees, and settlement rules are not integrated.
- For rigorous backtesting, acquire point-in-time intraday data with verified availability timestamps, audit the exact signal cutoff, and compare against a simple benchmark after fees.
