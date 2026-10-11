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

def build_signals(limit=8, current=None, test=False):
    current=current or now_et()
    universe=[]
    for ticker in WATCHLIST:
        df=prices(ticker)
        recent=opening_snapshot(df,current)
        if recent.empty: continue
        df=df[df.index<=recent.index[-1]]
        m=metrics(df)
        if not m: continue
        m['ticker']=ticker
        universe.append(m)
    if not universe: return pd.DataFrame(columns=FIELDS),pd.DataFrame()
    board=pd.DataFrame(universe).sort_values(['volatility_5m_pct','volume_ratio'],ascending=False)
    # Only use QQQ data known before the 9:25 cutoff.
    qqq_all=prices('QQQ')
    qqq_recent=opening_snapshot(qqq_all,current)
    qqq=qqq_all[qqq_all.index<=qqq_recent.index[-1]] if not qqq_recent.empty else pd.DataFrame()
    qm=metrics(qqq)
    trend=qm['momentum_15m_pct'] if qm else 0.0
    # Separate volatility selection from direction; avoid always selecting same stocks
    selected=board.head(limit)
    rows=[]
    run=current.strftime('%Y%m%dT%H%M%S%z')
    for _,m in selected.iterrows():
        for window in WINDOWS:
            # Heuristic directional score, NOT calibrated probability.
            raw = 0.5*m['momentum_15m_pct'] + 0.35*m['ema_spread_pct'] + 0.15*trend
            threshold = max(0.12,0.25*m['volatility_5m_pct'])*(1.0 if window==5 else 0.8 if window==15 else 0.7)
            signal = 'UP' if raw>threshold else 'DOWN' if raw< -threshold else 'NO TRADE'
            score = round(min(100,abs(raw)/max(threshold,0.01)*35),1)
            rows.append(dict(run_id=run,generated_at_et=current.isoformat(),ticker=m['ticker'],window_minutes=window,signal=signal,score=score,price=m['price'],price_time_et=m['price_time_et'],volatility_5m_pct=m['volatility_5m_pct'],volume_ratio=m['volume_ratio'],momentum_15m_pct=m['momentum_15m_pct'],market_trend_pct=round(trend,3),source='Yahoo Finance / yfinance (possibly delayed)',status=('TEST' if test else ('PENDING' if signal!='NO TRADE' else 'SKIPPED')),exit_price='',exit_time_et='',actual_return_pct='',correct='',run_type=('TEST' if test else 'LIVE_PAPER'),context_note='Overnight context is indicative only; Yahoo premarket quotes may be delayed'))
    return pd.DataFrame(rows,columns=FIELDS),board

def evaluate(log: pd.DataFrame):
    if log.empty: return log
    log=log.copy()
    for i,row in log.iterrows():
        if row['status']!='PENDING': continue
        try:
            generated=pd.Timestamp(row['generated_at_et']).tz_convert(ET)
            # Only score a run intended for opening bell, using first regular-session 9:30 bar as baseline.
            if not market_session(generated.date()): continue
            if generated.time() < dt.time(9,20) or generated.time()>=dt.time(9,30): continue
            target=generated.normalize()+pd.Timedelta(hours=9,minutes=30+int(row['window_minutes']))
            if pd.Timestamp.now(tz=ET)<target+pd.Timedelta(minutes=20): continue
            df=regular(prices(row['ticker'],period='5d'))
            if df.empty: continue
            today=df[df.index.date==generated.date()]
            start=today[today.index.time==dt.time(9,30)]
            finish=today[today.index.time==target.time()]
            if start.empty or finish.empty: continue
            # Exact 5-minute timestamp bars only; never substitute nearest bar.
            # 9:30 Open to 9:35/9:45/10:00 Open, not the quote displayed at 9:25.
            entry=float(start.iloc[0]['Open']); end=float(finish.iloc[0]['Open'])
            change=(end/entry-1)*100
            log.at[i,'price']=round(entry,4)
            log.at[i,'exit_price']=round(end,4)
            log.at[i,'exit_time_et']=finish.index[0].isoformat()
            log.at[i,'actual_return_pct']=round(change,4)
            log.at[i,'correct','run_type','context_note']=str((change>0 and row['signal']=='UP') or (change<0 and row['signal']=='DOWN'))
            log.at[i,'status']='COMPLETE'
        except Exception: continue
    return log
