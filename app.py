import streamlit as st
import pandas as pd
from pathlib import Path

st.set_page_config(page_title='Market Signal Lab', page_icon='📈', layout='wide')
st.title('📈 Market Signal Lab')
st.caption('Opening Bell Intelligence • Paper-trading research dashboard')
st.warning('Research only. Predictions are experimental, and no live brokerage or Trench.io feed is connected.')

uploaded = st.file_uploader('Upload a predictions CSV to analyze', type=['csv'])
if uploaded is not None:
    df = pd.read_csv(uploaded)
else:
    df = pd.read_csv(Path(__file__).parent / 'sample_predictions.csv')

required = {'date','ticker','window_minutes','direction','entry_price','exit_price'}
if not required.issubset(df.columns):
    st.error('Missing columns: ' + ', '.join(sorted(required - set(df.columns))))
    st.stop()

for col in ['entry_price','exit_price','window_minutes']:
    df[col] = pd.to_numeric(df[col], errors='coerce')
df['direction'] = df['direction'].astype(str).str.upper().str.strip()
valid = df['direction'].isin(['UP','DOWN']) & df['entry_price'].gt(0) & df['exit_price'].notna()
completed = df.loc[valid].copy()
completed['actual_return_pct'] = (completed['exit_price'] / completed['entry_price'] - 1) * 100
completed['correct'] = ((completed['direction'] == 'UP') & (completed['actual_return_pct'] > 0)) | ((completed['direction'] == 'DOWN') & (completed['actual_return_pct'] < 0))

c1,c2,c3 = st.columns(3)
c1.metric('Predictions logged', len(df))
c2.metric('Completed predictions', len(completed))
c3.metric('Directional accuracy', f'{completed.correct.mean():.1%}' if len(completed) else '—')

st.subheader('Prediction log')
st.dataframe(df, use_container_width=True, hide_index=True)
if len(completed):
    st.subheader('Accuracy by time window')
    summary = completed.groupby('window_minutes').agg(predictions=('correct','size'), accuracy=('correct','mean')).reset_index()
    summary['accuracy'] = (summary['accuracy']*100).round(1)
    st.dataframe(summary.rename(columns={'window_minutes':'Window (minutes)','predictions':'Predictions','accuracy':'Accuracy (%)'}), use_container_width=True, hide_index=True)
    st.bar_chart(summary.set_index('window_minutes')['accuracy'])

st.info('To update results, edit or upload a CSV. Scheduled ChatGPT reports do not sync automatically. The sample rows are fictional examples, not real trades.')
