from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
import plotly.express as px
from engine import WATCHLIST,prices,metrics,now_et

st.set_page_config(page_title='Market Signal Lab V5.0',page_icon='📈',layout='wide')
st.markdown('''<style> .block-container{padding-top:2rem;max-width:1350px} [data-testid="stMetric"]{background:#171e2b;padding:15px;border-radius:12px} </style>''',unsafe_allow_html=True)
st.title('📈 Market Signal Lab — V5.0')
st.caption('Intraday research · Rotating volatility scanner · Paper-trade research')
st.warning('Experimental research only. Yahoo Finance data may be delayed, incomplete, or stale. No Trench.io settlement feed, live execution, or proven predictive edge.')
base=Path(__file__).parent/'data'

@st.cache_data(ttl=30,show_spinner=False)
def get_data():
    p=base/'predictions.csv';b=base/'leaderboard.csv'
    return (pd.read_csv(p,keep_default_na=False) if p.exists() else pd.DataFrame(),pd.read_csv(b) if b.exists() else pd.DataFrame())

with st.sidebar:
    st.header('Controls')
    ticker=st.selectbox('Chart ticker',WATCHLIST)
    st.caption('Scheduled GitHub Actions can be delayed or skipped.')

@st.fragment(run_every="60s")
def live_dashboard():
    log,board=get_data()
    today=now_et().date()
    if not log.empty and 'generated_at_et' in log:
        parsed=pd.to_datetime(log['generated_at_et'],errors='coerce',utc=True)
        log=log.loc[parsed.dt.tz_convert('America/New_York').dt.date==today].copy()
    if not board.empty and 'price_time_et' in board:
        parsed=pd.to_datetime(board['price_time_et'],errors='coerce',utc=True)
        board=board.loc[parsed.dt.tz_convert('America/New_York').dt.date==today].copy()
    if log.empty:
        st.info("Waiting for today's first valid scan. No prior-day signals will be shown.")
    else:
        ts=pd.to_datetime(log.generated_at_et,errors='coerce',utc=True).max().tz_convert('America/New_York')
        lag=(pd.Timestamp(now_et())-ts).total_seconds()/60
        st.caption(f"Last saved scan: {ts.strftime('%Y-%m-%d %I:%M:%S %p ET')} ({lag:.0f} minutes ago)")
        if lag>25 and now_et().time()>=__import__('datetime').time(9,35) and now_et().time()<=__import__('datetime').time(16,0):
            st.error('STALE SCAN: predictions have not updated in 25+ minutes. Do not treat as current.')

    # Today's Picks reads saved predictions only; it never invents a live signal.
    st.subheader("🎯 Today's Picks")
    today=now_et().date()
    if log.empty or not {"generated_at_et","ticker","signal"}.issubset(log.columns):
        st.info("No saved predictions yet. Today's selections will appear after a valid automated scan.")
    else:
        picks=log.copy()
        picks["_generated_dt"]=pd.to_datetime(picks["generated_at_et"],errors="coerce",utc=True)
        picks=picks[picks["_generated_dt"].notna()].copy()
        picks["_day_et"]=picks["_generated_dt"].dt.tz_convert("America/New_York").dt.date
        picks=picks[picks["_day_et"]==today].copy()
        # Only display real scheduled paper signals; exclude weekend/manual test records.
        if "run_type" in picks.columns:
            picks=picks[picks["run_type"].astype(str).eq("LIVE_PAPER")]
        else:
            picks=picks.iloc[0:0]
        if picks.empty:
            st.info("No validated paper-trading picks for today. The scan may not have run yet, or it may have skipped stale data.")
        else:
            picks=picks.sort_values("_generated_dt",ascending=False)
            if "window_minutes" in picks.columns:
                picks=picks.head(250)
            st.caption("Latest 250 saved paper signals across all scans today (newest first). Refresh for new commits. Entry prices appear after evaluation.")
            show_cols=[c for c in ["ticker","signal","window_minutes","score","generated_at_et","price","price_time_et","status","exit_price","correct"] if c in picks.columns]
            st.dataframe(picks[show_cols].reset_index(drop=True),use_container_width=True,hide_index=True)
            st.caption(f"{picks['ticker'].nunique()} selected stocks · {len(picks)} time-window signals · Date: {today.isoformat()} ET")

    col1,col2,col3,col4=st.columns(4)
    complete=log[(log.status=='COMPLETE') & (log.get('run_type',pd.Series(['']*len(log))).eq('LIVE_PAPER'))] if not log.empty and 'status' in log else pd.DataFrame()
    valid=complete[complete['correct'].astype(str).isin(['True','False'])] if not complete.empty else pd.DataFrame()
    accuracy=round((valid['correct'].astype(str)=='True').mean()*100,1) if not valid.empty else None
    col1.metric('Tracked tickers',len(board))
    col2.metric('Predictions logged',len(log))
    col3.metric('Completed signals',len(valid))
    col4.metric('Directional accuracy',f'{accuracy}%' if accuracy is not None else '—')

    left,right=st.columns([1.35,1])
    with left:
        st.subheader('🔥 Volatility leaderboard')
        if board.empty: st.info('No scan data yet. Wait for a scheduled intraday scan or run it manually.')
        else:
            cols=[c for c in ['ticker','price','volatility_5m_pct','volume_ratio','momentum_15m_pct','price_time_et'] if c in board]
            st.dataframe(board[cols].head(20),use_container_width=True,hide_index=True)
            st.caption('Ranked by recent 5-minute return volatility. Check price_time_et for freshness; a high rank is not a recommendation.')
    with right:
        st.subheader('📉 Price history')
        df=prices(ticker)
    if not df.empty:
        df=df[df.index.date==now_et().date()]
        if df.empty: st.info('No quote data available for this ticker right now.')
        else:
            fig=px.line(df.tail(250).reset_index(),x=df.index.name or 'index',y='Close',title=f'{ticker} · latest available 5-minute bars')
            fig.update_layout(height=360,margin=dict(l=10,r=10,t=45,b=10))
            st.plotly_chart(fig,use_container_width=True)
            st.caption(f'Last observation: {df.index[-1].isoformat()} · Yahoo Finance, not Trench')

    st.subheader('🌏 Overnight market context (indicative)')
    context_path=base/'overnight_context.csv'
    # Context has no guaranteed current-day timestamp; do not display stale overnight rows.
    context_path=base/'overnight_context_disabled_until_timestamped.csv'
    if context_path.exists():
        context=pd.read_csv(context_path)
        st.dataframe(context,use_container_width=True,hide_index=True)
    else:
        st.info('Overnight context not available. Intraday scanning does not require it.')
    st.subheader('🎯 Intraday signal log')
    if log.empty: st.info('No automatic signals recorded yet. The first scan will create a log.')
    else:
        opts=['All']+sorted(log.ticker.dropna().unique().tolist())
        filt=st.selectbox('Filter ticker',opts)
        display=log if filt=='All' else log[log.ticker==filt]
        display=display.sort_values('generated_at_et',ascending=False)
        show=[c for c in ['generated_at_et','ticker','window_minutes','signal','score','status','price','price_time_et','exit_price','actual_return_pct','correct'] if c in display]
        st.dataframe(display[show].head(250),use_container_width=True,hide_index=True)
        st.download_button('Download prediction log',log.to_csv(index=False),'market_signal_log.csv','text/csv')
        st.caption('Old Sunday test rows are excluded from scored accuracy unless explicitly tagged LIVE_PAPER and completed. Score is a heuristic signal-strength index (0–100), NOT a calibrated probability of success. PENDING signals have not been validated.')
        if not valid.empty:
            by=valid.groupby('window_minutes')['correct'].apply(lambda s:(s.astype(str)=='True').mean()*100).reset_index(name='accuracy_pct')
            st.subheader('Accuracy by time window')
            st.bar_chart(by.set_index('window_minutes')['accuracy_pct'])

    st.divider()
    st.markdown('**How automation works:** GitHub Actions attempts a scan and evaluation every 10 minutes during trading hours. Each prediction uses only completed historical bars, with a next-bar opening-price proxy evaluated later. Schedules and Yahoo quotes may be delayed; these are research outcomes, not executable fills.')
    st.caption('No broker connection, no real-money trades, no prediction guarantee. Avoid using this dashboard as a basis for financial decisions without independent verification.')


live_dashboard()
