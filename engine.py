"""Market Signal Lab: experimental, reproducible signals. Not investment advice."""
from __future__ import annotations
import datetime as dt
from zoneinfo import ZoneInfo
import pandas_market_calendars as mcal
import numpy as np
import pandas as pd
import yfinance as yf

ET = ZoneInfo('America/New_York')
WATCHLIST = ['NVDA','TSLA','AMD','COIN','HOOD','RIOT','RKLB','SMCI','RBLX','SOFI','ASTS','SHOP','RIVN','AMZN','AAPL','MSFT','GOOGL','META','PLTR','SOXL','SMH','SPY','QQQ','TSM','UBER','GME','HIMS','ARM','DELL','INTC']
WINDOWS = [5,15,30]
FIELDS = ['run_id','generated_at_et','ticker','window_minutes','signal','score','price','price_time_et','volatility_5m_pct','volume_ratio','momentum_15m_pct','market_trend_pct','source','status','exit_price','exit_time_et','actual_return_pct','correct','run_type','context_note']

def now_et(): return dt.datetime.now(ET)

def market_session(day):
    calendar=mcal.get_calendar('NYSE')
    return not calendar.schedule(start_date=day,end_date=day).empty

def opening_snapshot(df, current):
    """Last 5m bar must be pre-open, same NY session, and fresh."""
    if df.empty: return pd.DataFrame()
    cutoff=current.replace(hour=9,minute=25,second=0,microsecond=0)
    df=df[(df.index.date==current.date()) & (df.index<cutoff)]
    if df.empty: return df
    last=df.index[-1].to_pydatetime()
    if not (dt.time(9,0)<=last.time()<dt.time(9,25)): return pd.DataFrame()
    if (current-last).total_seconds()>12*60: return pd.DataFrame()
    return df


def prices(ticker: str, period='5d'):
    try:
        df = yf.Ticker(ticker).history(period=period, interval='5m', prepost=True, auto_adjust=True)
        if df is None or df.empty: return pd.DataFrame()
        df = df[['Open','High','Low','Close','Volume']].dropna(subset=['Close']).copy()
        df.index = pd.to_datetime(df.index, utc=True).tz_convert(ET)
        return df[~df.index.duplicated(keep='last')].sort_index()
    except Exception:
        return pd.DataFrame()

def regular(df):
    if df.empty: return df
    return df.between_time('09:30','15:59')

def metrics(df):
    reg = regular(df)
    if len(reg)<18: return None
    last_day = reg.index[-1].date()
    session = reg[reg.index.date==last_day]
    rets = reg['Close'].pct_change().dropna()
    recent = rets.tail(72)
    vol = float(recent.std()*100) if len(recent)>5 else 0
    v = session['Volume'].tail(1).iloc[0]
    base = reg['Volume'].tail(72).median()
    ratio = float(v/base) if base>0 else 0
    close = df['Close']
    mom = float((close.iloc[-1]/close.iloc[-4]-1)*100) if len(close)>4 else 0
    ema9 = float(close.ewm(span=9,adjust=False).mean().iloc[-1])
    ema21 = float(close.ewm(span=21,adjust=False).mean().iloc[-1])
    return {'volatility_5m_pct':round(vol,4),'volume_ratio':round(ratio,3),'momentum_15m_pct':round(mom,3),'ema_spread_pct':round((ema9/ema21-1)*100,4),'price':round(float(close.iloc[-1]),4),'price_time_et':df.index[-1].isoformat()}

def market_context():
    df=prices('QQQ'); m=metrics(df)
    return m['momentum_15m_pct'] if m else 0.0

def completed_bars(df, current):
    """Only regular-session 5-minute bars whose end is at least 2 minutes old."""
    reg=regular(df)
    if reg.empty: return reg
    reg=reg[(reg.index.date==current.date()) &
            (reg.index + pd.Timedelta(minutes=7) <= pd.Timestamp(current))]
    if reg.empty or (pd.Timestamp(current)-reg.index[-1]) > pd.Timedelta(minutes=17):
        return reg.iloc[0:0]
    return reg


def build_signals(limit=8, current=None, test=False):
    current=current or now_et()
    universe=[]
    for ticker in WATCHLIST:
        df=prices(ticker)
        recent=completed_bars(df,current)
        if recent.empty: continue
        history=df[df.index<=recent.index[-1]]
        m=metrics(history)
        if not m: continue
        m['ticker']=ticker
        universe.append(m)
    if not universe: return pd.DataFrame(columns=FIELDS),pd.DataFrame()
    board=pd.DataFrame(universe).sort_values(['volatility_5m_pct','volume_ratio'],ascending=False)
    qdf=prices('QQQ')
    qrecent=completed_bars(qdf,current)
    qm=metrics(qdf[qdf.index<=qrecent.index[-1]]) if not qrecent.empty else None
    trend=qm['momentum_15m_pct'] if qm else 0.0
    rows=[]
    run=current.strftime('%Y%m%dT%H%M%S%z')
    # The entry is the OPEN of the first bar strictly AFTER the signal's generation.
    # It is assigned only during evaluation, never estimated from a past quote.
    entry=pd.Timestamp(current).ceil('5min')
    if entry<=pd.Timestamp(current): entry+=pd.Timedelta(minutes=5)
    for _,m in board.head(limit).iterrows():
        for window in WINDOWS:
            raw=0.5*m['momentum_15m_pct']+0.35*m['ema_spread_pct']+0.15*trend
            threshold=max(0.12,0.25*m['volatility_5m_pct'])*(1.0 if window==5 else 0.8 if window==15 else 0.7)
            signal='UP' if raw>threshold else 'DOWN' if raw< -threshold else 'NO TRADE'
            score=round(min(100,abs(raw)/max(threshold,0.01)*35),1)
            rows.append(dict(run_id=run,generated_at_et=current.isoformat(),ticker=m['ticker'],window_minutes=window,signal=signal,score=score,price='',price_time_et=m['price_time_et'],volatility_5m_pct=m['volatility_5m_pct'],volume_ratio=m['volume_ratio'],momentum_15m_pct=m['momentum_15m_pct'],market_trend_pct=round(trend,3),source='Yahoo Finance / yfinance (delayed research data)',status=('TEST' if test else ('PENDING' if signal!='NO TRADE' else 'SKIPPED')),exit_price='',exit_time_et='',actual_return_pct='',correct='',run_type=('TEST' if test else 'LIVE_PAPER'),context_note=f'Intraday; intended next-bar entry {entry.isoformat()}; historical bar-open proxy, not executable fill'))
    return pd.DataFrame(rows,columns=FIELDS),board


def build_opening_signals(limit=8,current=None):
    """Preopen-only hypotheses. Never use a 09:30+ bar."""
    current=current or now_et()
    if not (dt.time(9,20)<=current.time()<dt.time(9,30)):
        return pd.DataFrame(columns=FIELDS),pd.DataFrame()
    universe=[]
    for ticker in WATCHLIST:
        df=prices(ticker)
        if df.empty: continue
        # Pre-market bar labels mark the START of a five-minute interval.
        # Require a bar ending at least two minutes before generation.
        pre=df[(df.index.date==current.date()) &
               (df.index.time>=dt.time(8,0)) &
               (df.index.time<dt.time(9,30)) &
               (df.index+pd.Timedelta(minutes=7)<=pd.Timestamp(current))]
        if len(pre)<4 or (pd.Timestamp(current)-pre.index[-1]).total_seconds()>17*60: continue
        hist=df[df.index<=pre.index[-1]]
        reg=regular(hist)
        if len(reg)<18: continue
        m=metrics(hist)
        if not m: continue
        m['momentum_15m_pct']=round(float((pre.Close.iloc[-1]/pre.Close.iloc[-4]-1)*100),3)
        m['ema_spread_pct']=round(float((pre.Close.ewm(span=9,adjust=False).mean().iloc[-1]/pre.Close.ewm(span=21,adjust=False).mean().iloc[-1]-1)*100),4)
        m['price']=round(float(pre.Close.iloc[-1]),4)
        m['price_time_et']=pre.index[-1].isoformat()
        m['ticker']=ticker
        universe.append(m)
    if not universe:return pd.DataFrame(columns=FIELDS),pd.DataFrame()
    board=pd.DataFrame(universe).sort_values(['volatility_5m_pct','volume_ratio'],ascending=False)
    rows=[]; run=current.strftime('%Y%m%dT%H%M%S%z')
    for _,m in board.head(limit).iterrows():
        for window in WINDOWS:
            raw=0.6*m['momentum_15m_pct']+0.4*m['ema_spread_pct']
            threshold=max(0.15,0.3*m['volatility_5m_pct'])
            signal='UP' if raw>threshold else 'DOWN' if raw< -threshold else 'NO TRADE'
            rows.append(dict(run_id=run,generated_at_et=current.isoformat(),ticker=m['ticker'],window_minutes=window,signal=signal,score=round(min(100,abs(raw)/threshold*35),1),price='',price_time_et=m['price_time_et'],volatility_5m_pct=m['volatility_5m_pct'],volume_ratio=m['volume_ratio'],momentum_15m_pct=m['momentum_15m_pct'],market_trend_pct='',source='Yahoo Finance / yfinance (premarket; delayed research data)',status='PENDING' if signal!='NO TRADE' else 'SKIPPED',exit_price='',exit_time_et='',actual_return_pct='',correct='',run_type='LIVE_PAPER',context_note='OPENING_BELL; 09:30 ET entry proxy, not executable fill; premarket bars only'))
    return pd.DataFrame(rows,columns=FIELDS),board

def evaluate(log: pd.DataFrame, current=None):
    if log.empty: return log
    current=current or now_et()
    log=log.copy()
    # Cache downloads once per ticker, not once per signal.
    price_cache={}
    for i,row in log.iterrows():
        if str(row.get('status'))!='PENDING' or str(row.get('run_type'))!='LIVE_PAPER': continue
        try:
            generated=pd.Timestamp(row['generated_at_et']).tz_convert(ET)
            if not market_session(generated.date()): continue
            entry=generated.replace(hour=9,minute=30,second=0,microsecond=0) if 'OPENING_BELL' in str(row.get('context_note','')) else generated.ceil('5min')
            if 'OPENING_BELL' not in str(row.get('context_note','')) and entry<=generated: entry+=pd.Timedelta(minutes=5)
            target=entry+pd.Timedelta(minutes=int(row['window_minutes']))
            if target.time()>dt.time(16,0): continue
            # Wait for target bar and publication latency.
            if pd.Timestamp(current)<target+pd.Timedelta(minutes=12): continue
            ticker=row['ticker']
            if ticker not in price_cache: price_cache[ticker]=regular(prices(ticker,period='5d'))
            df=price_cache[ticker]
            if df.empty: continue
            start=df[df.index==entry]
            finish=df[df.index==target]
            if start.empty or finish.empty: continue
            first=float(start.iloc[0]['Open']); last=float(finish.iloc[0]['Open'])
            if first<=0 or last<=0: continue
            change=(last/first-1)*100
            log.at[i,'price']=round(first,4)
            log.at[i,'exit_price']=round(last,4)
            log.at[i,'exit_time_et']=target.isoformat()
            log.at[i,'actual_return_pct']=round(change,4)
            log.at[i,'correct']=str((change>0 and row['signal']=='UP') or (change<0 and row['signal']=='DOWN'))
            log.at[i,'status']='COMPLETE'
        except Exception as exc:
            print(f"Could not evaluate {row.get('ticker')}: {exc}")
    return log
