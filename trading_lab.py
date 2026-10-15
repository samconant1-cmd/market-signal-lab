"""Additional paper-trading tools; no orders or broker integrations."""
from pathlib import Path
import datetime as dt
import pandas as pd
import streamlit as st
import yfinance as yf

FUTURES = {'Micro Nasdaq (MNQ)':'MNQ=F','Micro S&P (MES)':'MES=F','E-mini Nasdaq (NQ)':'NQ=F','E-mini S&P (ES)':'ES=F'}
TICK_DOLLARS = {'MNQ':0.50,'MES':1.25,'NQ':5.00,'ES':12.50}
TICK_SIZE = {'MNQ':0.25,'MES':0.25,'NQ':0.25,'ES':0.25}

@st.cache_data(ttl=300,show_spinner=False)
def indicative_snapshot(symbol):
    try:
        df=yf.Ticker(symbol).history(period='2d',interval='5m',prepost=True,auto_adjust=False)
        if df is None or df.empty:return None
        row=df.dropna(subset=['Close']).iloc[-1]
        if pd.isna(row['Close']):return None
        return float(row['Close']),str(df.dropna(subset=['Close']).index[-1])
    except Exception:return None

def render_trading_lab(base, now_et, market_session):
    st.divider()
    st.header('🧭 Day Trading Intelligence · Stocks + Futures')
    st.caption('New optional tools below the original dashboard. Research and manual paper trading only; no live orders, guaranteed fills, or prop-firm rule verification.')
    now=now_et()
    if not market_session(now.date()):
        st.info('NYSE cash stock market closed today. Futures may have a different holiday/session schedule; check the exchange calendar.')
    else:st.caption(f'NYSE calendar: regular session scheduled today · checked {now.strftime("%Y-%m-%d %H:%M ET")}')
    tabs=st.tabs(['Market command center','Stock research','Futures research','Trade planner','Prop evaluation','Paper journal'])
    with tabs[0]:
        st.subheader('Cross-market watch')
        st.write('Futures quotes below are indicative delayed Yahoo Finance observations, not live executable bids/asks. An exchange quote feed is required for reliable execution.')
        for label,symbol in FUTURES.items():
            result=indicative_snapshot(symbol)
            if result:st.write(f'**{label}** ({symbol}) — {result[0]:,.2f} · last bar timestamp: {result[1]}')
            else:st.write(f'**{label}** — quote unavailable; no price assumed')
        st.caption('Futures and stock exposures can overlap. NQ/MNQ and technology stocks are often correlated; consider combined portfolio risk.')
    with tabs[1]:
        st.subheader('Rotating stock candidates')
        st.write('The original volatility leaderboard remains above. Use it as a research queue, not as an executable trade list.')
        board_path=base/'leaderboard.csv'
        if board_path.exists():
            try:
                board=pd.read_csv(board_path)
                cols=[c for c in ['ticker','price','volatility_5m_pct','volume_ratio','momentum_15m_pct','price_time_et'] if c in board.columns]
                st.dataframe(board[cols].head(12),hide_index=True,use_container_width=True)
            except Exception as exc:st.warning(f'Leaderboard could not be read: {exc}')
        else:st.info('No stock scanner results saved yet.')
        st.caption('A future upgrade can add timestamped catalyst feeds, spread and liquidity filters, and calibrated setup scoring. These are not currently computed.')
    with tabs[2]:
        st.subheader('Futures contract sizing reference')
        st.dataframe(pd.DataFrame([{'Contract':k,'Tick size (points)':TICK_SIZE[k],'USD/tick/contract':TICK_DOLLARS[k]} for k in ['MES','MNQ','ES','NQ']]),hide_index=True,use_container_width=True)
        st.caption('Contract specifications are general references. Verify current specifications, margins, permitted contracts and trading hours with the exchange and prop firm.')
        st.write('Potential setups to test: overnight-range break, opening-range break, VWAP reclaim/rejection. No directional signal is generated without validated as-of data.')
    with tabs[3]:
        st.subheader('Risk, position sizing and R multiple')
        market=st.radio('Instrument', ['Stock','Futures'],horizontal=True,key='planner_market')
        a,b,c=st.columns(3)
        with a: entry=st.number_input('Planned entry',min_value=0.0001,value=100.0,step=0.25,format='%.4f')
        with b: stop=st.number_input('Stop price',min_value=0.0001,value=99.0,step=0.25,format='%.4f')
        with c: target=st.number_input('Target price',min_value=0.0001,value=102.0,step=0.25,format='%.4f')
        side=st.radio('Direction',['Long','Short'],horizontal=True)
        budget=st.number_input('Maximum planned risk ($)',min_value=1.0,value=50.0,step=5.0)
        fees=st.number_input('Estimated round-trip fees + slippage ($ per share/contract)',min_value=0.0,value=0.0,step=0.25)
        contract=st.selectbox('Contract',list(TICK_DOLLARS),key='planner_contract') if market=='Futures' else None
        direction=1 if side=='Long' else -1
        risk_points=(entry-stop)*direction
        reward_points=(target-entry)*direction
        if risk_points<=0 or reward_points<=0:st.error('For a long, stop < entry < target. For a short, target < entry < stop.')
        else:
            multiplier=TICK_DOLLARS[contract]/TICK_SIZE[contract] if contract else 1.0
            risk_unit=risk_points*multiplier+fees
            reward_unit=reward_points*multiplier-fees
            qty=max(0,int(budget//risk_unit)) if risk_unit>0 else 0
            st.metric('Maximum whole shares/contracts',qty)
            st.metric('Estimated planned risk',f'${qty*risk_unit:,.2f}')
            st.metric('Net reward / risk',f'{reward_unit/risk_unit:.2f} R' if risk_unit>0 else '—')
            if qty==0:st.warning('Risk budget is too small for one unit at this stop distance.')
            if contract and abs(risk_points/TICK_SIZE[contract]-round(risk_points/TICK_SIZE[contract]))>1e-5:st.warning('Stop distance is not aligned to the contract tick size.')
            st.caption('Illustrative sizing only. Stop orders can slip, gaps can exceed planned risk, and fees vary.')
    with tabs[4]:
        st.subheader('Evaluation account risk budget')
        balance=st.number_input('Nominal evaluation account size ($)',min_value=1000.0,value=50000.0,step=1000.0)
        loss=st.number_input('Maximum permitted loss ($)',min_value=1.0,value=2000.0,step=100.0)
        current=st.number_input('Current realized/unrealized P&L relative to start ($)',value=0.0,step=100.0)
        buffer=st.number_input('Safety buffer ($)',min_value=0.0,value=300.0,step=50.0)
        st.metric('Simple remaining loss allowance',f'${max(0,loss+current-buffer):,.2f}')
        st.warning('This simplified calculation is NOT a trailing drawdown model. Firm-specific EOD/intraday trailing rules, daily loss limits, payout rules, and unrealized P&L treatment must be verified before trading.')
        st.caption('Do not size trades using nominal account balance as if it were your available drawdown.')
    with tabs[5]:
        st.subheader('Manual paper-trade journal')
        st.caption('Journal entries are local to this running app only if its storage persists. On hosted Streamlit deployments, local files may be lost on redeploy; export CSV regularly.')
        journal=base/'paper_journal.csv'
        columns=['logged_at_et','instrument','asset_class','side','entry','exit','quantity','fees','net_pnl','notes']
        if journal.exists():
            try: saved=pd.read_csv(journal)
            except Exception:saved=pd.DataFrame(columns=columns)
        else:saved=pd.DataFrame(columns=columns)
        with st.form('journal_form'):
            c1,c2,c3=st.columns(3)
            with c1: sym=st.text_input('Symbol',value='MES').upper().strip();asset=st.selectbox('Asset class',['Stock','Futures'])
            with c2: side=st.selectbox('Side',['Long','Short']);quantity=st.number_input('Shares / contracts',min_value=1,value=1)
            with c3: en=st.number_input('Entry',min_value=0.0001,value=100.0);ex=st.number_input('Exit',min_value=0.0001,value=101.0)
            fee=st.number_input('Total fees/slippage ($)',min_value=0.0,value=0.0)
            notes=st.text_input('Setup / lesson (optional)')
            submit=st.form_submit_button('Save paper trade')
        if submit:
            if asset=='Futures' and sym not in TICK_DOLLARS:st.error('Use MES, MNQ, ES or NQ for futures P&L calculations.')
            else:
                mult=TICK_DOLLARS[sym]/TICK_SIZE[sym] if asset=='Futures' else 1
                pnl=(ex-en)*(1 if side=='Long' else -1)*quantity*mult-fee
                row=dict(zip(columns,[now.isoformat(),sym,asset,side,en,ex,quantity,fee,round(pnl,2),notes]))
                saved=pd.concat([saved,pd.DataFrame([row])],ignore_index=True)
                try:saved.to_csv(journal,index=False);st.success('Paper trade saved to this app instance.')
                except Exception as exc:st.error(f'Unable to save journal: {exc}')
        if not saved.empty:
            st.metric('Journal net P&L',f'${pd.to_numeric(saved.net_pnl,errors="coerce").sum():,.2f}')
            st.dataframe(saved.tail(100),hide_index=True,use_container_width=True)
            st.download_button('Export paper journal CSV',saved.to_csv(index=False),'paper_journal.csv','text/csv')
        else:st.info('No manual paper trades logged yet.')
