# Market Signal Lab — Version 2

A Streamlit research dashboard that ranks a configurable watchlist by recent intraday volatility, displays a price-history chart, and analyzes an uploaded prediction CSV.

## Deploy
1. Open your GitHub `market-signal-lab` repository.
2. Replace `app.py`, `requirements.txt`, `sample_predictions.csv`, and optionally `README.md` with the files in this folder. Keep them in the repository root (not in a subfolder).
3. Commit changes to the same branch Streamlit deploys (`main` if that is your branch).
4. Streamlit Community Cloud should redeploy automatically. If not, open the app settings and reboot/redeploy.

## Data limitations
- Uses `yfinance` / Yahoo Finance, which is unofficial and may be delayed, blocked, or unavailable.
- Prices do not represent Trench.io's displayed prices or settlement oracle.
- The ranking uses standard deviation of 5-minute returns from the last five days of available regular-session data. It does not predict the next price movement.
- Last-bar volume / median is NOT a time-of-day-adjusted relative volume metric.
- On weekends or market holidays the latest price is stale.
- The default prediction log is fictional demonstration data, not verified performance.
- Uploaded CSVs are processed for the current app session; they are not a durable multi-user database.
- This app does not place trades or automatically import scheduled ChatGPT reports.
