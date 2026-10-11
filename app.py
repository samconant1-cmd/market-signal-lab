import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime

st.set_page_config(page_title='Market Signal Lab V2', page_icon='📈', layout='wide')
st.title('📈 Market Signal Lab — V2')
st.caption('Volatility scanner • Market watchlist • Paper-trading research')
st.warning('Research only. Yahoo Finance quotes may be delayed or unavailable. This is NOT a Trench.io price or settlement feed. No orders are placed.')

UNIVERSE = ['NVDA','TSLA','AMD','AAPL','AMZN','MSFT','META','GOOGL','COIN','HOOD','RBLX','RIOT','RIVN','RKLB','SHOP','SMCI','SOFI','ASTS','GME','CRWD','DELL','INTC','TSM','U','UBER','SPCX','SOXL','SMH','DIA','XLE','TLT','SPY','QQQ']
# SPCX is an optional Trench display ticker; exclude it from Yahoo requests unless it has exchange data.
UNIVERSE = [x for x in UNIVERSE if x != 'SPCX']

@st.cache_data(ttl=300, show_spinner=False)
def get_history(symbols, period='5d', interval='5m'):
    results = {}
    for ticker in symbols:
        try:
            df = yf.Ticker(ticker).history(period=period, interval=interval, prepost=False, auto_adjust=True)
            if not df.empty and {'Close','Volume','High','Low'}.issubset(df.columns):
                results[ticker] = df.dropna(subset=['Close'])
        except Exception:
            pass
    return results

st.sidebar.header('Scanner settings')
selected = st.sidebar.multiselect('Symbols to scan', UNIVERSE, default=['NVDA','TSLA','AMD','COIN','HOOD','RBLX','RIOT','RKLB','SOFI','SMCI','AAPL','SPY'])
top_n = st.sidebar.slider('Number of results', 3, 20, 8)
if st.sidebar.button('Refresh market data'):
    get_history.clear()
st.sidebar.caption('Yahoo Finance data is an unofficial research feed. Availability, latency, and permitted use may vary. Historical volatility is not a forecast.')

if not selected:
    st.info('Select at least one symbol in the sidebar.')
    st.stop()

with st.spinner('Loading recent intraday prices...'):
    history = get_history(selected)

rows = []
for ticker, df in history.items():
    if len(df) < 15:
        continue
    close = df['Close'].astype(float)
    returns = close.pct_change().dropna()
    if returns.empty:
        continue
    # Standard deviation of recent 5-minute returns, expressed in percent.
    vol_pct = float(returns.std() * 100)
    # Range in last session, as % of its opening price.
    day = df.index[-1].date()
    today = df[df.index.date == day]
    if today.empty:
        continue
    session_range = float((today['High'].max()-today['Low'].min())/today['Open'].iloc[0]*100) if today['Open'].iloc[0] else np.nan
    # Last-bar volume relative to the median of recent bars; a crude activity proxy, not time-of-day adjusted RVOL.
    vols = df['Volume'].astype(float)
    median_vol = float(vols[vols>0].tail(100).median()) if (vols>0).any() else np.nan
    activity = float(vols.iloc[-1]/median_vol) if median_vol and not np.isnan(median_vol) else np.nan
    last_time = str(df.index[-1])
    rows.append({'Ticker':ticker,'Last observed ($)':round(float(close.iloc[-1]),3),'5m volatility (%)':round(vol_pct,3),'Last-session range (%)':round(session_range,2),'Last-bar volume / median':round(activity,2) if pd.notna(activity) else np.nan,'Last observation':last_time})

if not rows:
    st.error('No usable price data returned. Yahoo Finance may be unavailable or the market data may be limited. Try fewer symbols or refresh later.')
    st.stop()

scan = pd.DataFrame(rows).sort_values('5m volatility (%)', ascending=False)
leaders = scan.head(top_n)
a,b,c = st.columns(3)
a.metric('Symbols with data',len(scan))
b.metric('Most volatile (recent 5m)',scan.iloc[0]['Ticker'])
c.metric('Data source','Yahoo Finance')
st.subheader('🔥 Volatility leaderboard')
st.caption('Ranked by standard deviation of recent 5-minute percentage returns across available regular-session bars. This is measured historical volatility, not a trade recommendation.')
st.dataframe(leaders, hide_index=True, use_container_width=True)
st.subheader('📉 Price history')
choice = st.selectbox('View symbol',scan['Ticker'].tolist())
chart_df = history[choice]
st.line_chart(chart_df['Close'], use_container_width=True)
st.caption('Intraday history can be stale outside market hours; timestamps are shown in the table above. Prices may differ from Trench.io.')
st.subheader('🧪 Prediction log')
st.caption('Upload your own CSV. Sample rows are clearly marked as demonstration data; they are not real forecasts or trading outcomes.')
uploaded = st.file_uploader('Upload predictions CSV',type='csv')
try:
    if uploaded:
        predictions = pd.read_csv(uploaded)
        source = 'Uploaded CSV'
    else:
        predictions = pd.read_csv('sample_predictions.csv')
        source = 'DEMO SAMPLE — not actual predictions'
    st.write(source)
    st.dataframe(predictions,hide_index=True,use_container_width=True)
    required={'direction','entry_price','exit_price','window_minutes'}
    if required.issubset(predictions.columns):
        d=predictions.copy()
        d['entry_price']=pd.to_numeric(d['entry_price'],errors='coerce')
        d['exit_price']=pd.to_numeric(d['exit_price'],errors='coerce')
        d=d.dropna(subset=['entry_price','exit_price'])
        d=d[d['direction'].astype(str).str.upper().isin(['UP','DOWN'])]
        if not d.empty:
            d['correct']=np.where(d['direction'].str.upper()=='UP',d['exit_price']>d['entry_price'],d['exit_price']<d['entry_price'])
            st.metric('Directional accuracy ('+source+')',f"{d['correct'].mean()*100:.1f}%")
            st.dataframe(d.groupby('window_minutes')['correct'].agg(['count','mean']).rename(columns={'count':'Completed','mean':'Accuracy (fraction)'}),use_container_width=True)
except Exception as exc:
    st.error(f'Could not load prediction log: {exc}')
st.divider()
st.info('Next step: add a reliable licensed market-data source, time-of-day-adjusted relative volume, overnight market indicators, and a persistent prediction database. ChatGPT scheduled reports do not automatically sync with this app.')
