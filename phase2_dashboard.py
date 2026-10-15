"""Optional Phase 2 Streamlit dashboard, shown below the existing six tabs."""
from pathlib import Path
import pandas as pd
import streamlit as st

def render_phase2(base:Path):
    st.divider();st.header('🧪 Phase 2 · Automated Stocks + Futures Signals')
    st.caption('Heuristic research signals only; delayed Yahoo data. No trade execution, verified fills, or calibrated success probabilities.')
    p=base/'phase2_signals.csv';rank=base/'phase2_candidates.csv'
    if not p.exists():
        st.info('No Phase 2 runs saved. Enable the Phase 2 GitHub Actions workflow; scans only run during regular US stock sessions.')
        return
    try:df=pd.read_csv(p,keep_default_na=False)
    except Exception as exc:st.error(f'Cannot read Phase 2 signals: {exc}');return
    if df.empty:return
    dates=pd.to_datetime(df.generated_at_et,utc=True,errors='coerce').dt.tz_convert('America/New_York')
    today=pd.Timestamp.now(tz='America/New_York').date()
    current=df[dates.dt.date==today].copy()
    st.caption(f'Latest saved generation: {dates.max()} · latest display date: {today} ET. Signals are NOT live quotes.')
    if current.empty:st.warning('No signals generated today; previous-day signals are not presented as current.')
    else:
        st.subheader('Today’s timestamped hypotheses')
        columns=[c for c in ['generated_at_et','asset_class','ticker','window_minutes','signal','score','reference_price','reference_time_et','status','entry_price','exit_price','correct'] if c in current]
        st.dataframe(current[columns].sort_values('generated_at_et',ascending=False).head(150),use_container_width=True,hide_index=True)
    completed=df[(df.status=='COMPLETE') & (df.correct.astype(str).isin(['True','False']))].copy()
    st.subheader('Out-of-sample paper results (not executable fills)')
    if completed.empty:st.info('No verified historical-bar outcomes yet.')
    else:
        stats=completed.groupby(['asset_class','window_minutes']).agg(signals=('correct','size'),accuracy=('correct',lambda x:round((x.astype(str)=='True').mean()*100,1))).reset_index()
        st.dataframe(stats,use_container_width=True,hide_index=True)
        st.caption('Directional accuracy excludes NO TRADE and pending signals; it does not measure profitability or slippage.')
    if rank.exists():
        st.subheader('Latest research candidates')
        try:
            candidates=pd.read_csv(rank)
            st.dataframe(candidates[[c for c in ['asset_class','ticker','score','volatility_pct','relative_volume','momentum_pct','reference_price','reference_time_et'] if c in candidates]].head(25),use_container_width=True,hide_index=True)
        except Exception as exc:st.warning(f'Candidate file unavailable: {exc}')
    st.download_button('Download Phase 2 signal history',df.to_csv(index=False),'phase2_signals.csv','text/csv')
