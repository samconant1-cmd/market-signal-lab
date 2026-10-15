# Market Signal Lab 3.0 additive expansion

This archive retains the uploaded repository files and historical data. `app.py` now appends the `trading_lab.py` tools beneath the legacy dashboard. Trench.io references were removed from the user-facing dashboard.

## Install
1. Back up the current GitHub repository.
2. Copy **app.py** and **trading_lab.py** to the repository root (same folder as engine.py).
3. Commit both files. Streamlit should redeploy with the new lower section.
4. Keep your existing data/ folder and workflows; this version does not change their automation.
5. Validate Streamlit deployment logs and confirm the original dashboard still displays.

## Notes
- Futures observations use Yahoo Finance 5-minute data and may be delayed/stale. No futures forecasts are issued yet.
- The new tools are exploratory and do not change the existing signal engine or scoring.
- The paper journal uses local app storage, which is ephemeral on many cloud hosts. Export CSV to preserve entries.
- The existing scanner is gated to 09:35–15:20 ET, despite its workflow name; a verified 09:25 premarket engine is a separate future feature.
- Evaluation risk calculator is simplified, not a prop-firm-specific trailing drawdown implementation.
