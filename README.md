# Market Signal Lab V3

A research-only Streamlit dashboard with a volatility leaderboard, 5/15/30-minute heuristic signals, and CSV-based scoring.

## Install on existing V2 repository

1. Extract the ZIP. Upload **app.py**, **engine.py**, **runner.py**, **requirements.txt**, **README.md**, and the **data** folder to the root of your GitHub repository. **Also upload the hidden `.github/workflows/morning-signals.yml` file**, preserving that path. GitHub's web uploader may hide dot-folders; use **Add file > Create new file** and type `.github/workflows/morning-signals.yml`, then paste its content if needed.
2. Commit on your deployment branch (`main` if that's the branch Streamlit uses). Streamlit redeploys the updated app.
3. In GitHub, open **Actions** > **Market Signal Lab scheduled scanner** > **Enable workflow** if prompted. Check **Settings > Actions > General > Workflow permissions > Read and write permissions** if commits fail with permission denied.
4. Under **Actions**, choose **Run workflow**, mode `scan`, to populate the first leaderboard and test the app. This manual test is NOT an opening-bell prediction. You may delete test rows before the next session.
5. Check workflow run logs for data errors. The dashboard loads saved data from `data/` after Actions commits it.

## Scheduling limitations

GitHub Actions cron is UTC and may run late, be dropped, or be disabled after inactivity. The workflow tries multiple times during the New York 9:15–9:35 AM and 10:00–10:35 AM windows and the Python runner prevents duplicate daily scans. **It cannot guarantee execution at 9:25 AM**. If the run happens after the opening, its signals must not be treated as pre-open forecasts. Yahoo data may be delayed. US holidays are not specifically excluded.

## Scoring limitations

Signals use recent 5-minute momentum, EMA spread, and QQQ momentum. Volatility selects the candidates; it does not predict direction. Signal-strength score is **not a probability**. Outcome evaluation compares the **9:30 opening bar Open** to the **9:35, 9:45, or 10:00 bar Open**; this is a reproducible proxy, not Trench settlement. Because the engine uses the last available price, signals may be stale. No look-ahead testing, fees, spread, slippage, or trading execution is included. Do not use with real money.

## Privacy

The repository may be private, but check Streamlit's app sharing settings independently. The dashboard does not require API keys or passwords.

## Local test

`pip install -r requirements.txt`

`python runner.py --mode scan --force`

`streamlit run app.py`
