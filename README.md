# Market Signal Lab
Mobile-friendly Streamlit dashboard for experimental opening-bell stock predictions.

## Deploy
1. Create a GitHub repository (private if preferred).
2. Upload `app.py`, `requirements.txt`, and `sample_predictions.csv` to the repository root.
3. In Streamlit Community Cloud, choose **Create app**, select the GitHub repository, branch `main`, and entrypoint `app.py`.
4. Review the deployed app's visibility settings. Private GitHub repositories do not by themselves guarantee a private deployed app.

## Data
Upload a CSV with columns `date,ticker,window_minutes,direction,entry_price,exit_price`. Use `UP` or `DOWN` for direction. Blank exit prices remain unscored. Accuracy is a directional score, not a profit measure. Sample data is fictional.

This starter has no live feeds, automatic scheduled report ingestion, or real-money trading functionality.
