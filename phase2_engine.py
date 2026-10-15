"""Phase 2 automated, timestamped research signals. No execution or claimed fills."""
from __future__ import annotations
import datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import yfinance as yf
import pandas_market_calendars as mcal

ET=ZoneInfo('America/New_York')
DATA=Path(__file__).resolve().parent/'data'
SIGNALS=DATA/'phase2_signals.csv'
RANKS=DATA/'phase2_candidates.csv'
STOCKS=['NVDA','TSLA','AMD','PLTR','COIN','HOOD','RBLX','AMZN','AAPL','MSFT','META','GOOGL','SOFI','SMCI','ARM','TSM','UBER','SHOP','RIVN','INTC','AVGO','MU','MSTR','RKLB','GME','SPY','QQQ','SMH','SOXL','DELL','HIMS','ASTS']
FUTURES={'MES':'MES=F','MNQ':'MNQ=F','ES':'ES=F','NQ':'NQ=F'}
COLUMNS=['id','generated_at_et','asset_class','ticker','source_symbol','window_minutes','signal','score','reference_price','reference_time_et','entry_time_et','entry_price','exit_time_et','exit_price','return_pct','correct','status','source','setup','volatility_pct','relative_volume','momentum_pct','market_alignment','note']

def nyse_session(day):
    return not mcal.get_calendar('NYSE').schedule(start_date=day,end_date=day).empty

def fetch(symbol):
    try:
        df=yf.Ticker(symbol).history(period='5d',interval='5m',prepost=True,auto_adjust=False)
        if df is None or df.empty:return pd.DataFrame()
        df=df[['Open','High','Low','Close','Volume']].dropna(subset=['Open','Close']).copy()
        df.index=pd.to_datetime(df.index,utc=True).tz_convert(ET)
        return df[~df.index.duplicated(keep='last')].sort_index()
    except Exception as e:
        print('Data unavailable',symbol,str(e)[:150]);return pd.DataFrame()

def completed(df,now,asset):
    if df.empty:return df
    # Yahoo five-minute timestamps denote bar START; allow two-minute publication buffer.
    cutoff=pd.Timestamp(now)-pd.Timedelta(minutes=7)
    df=df[(df.index<=cutoff)&(df.index.date==now.date())]
    if asset=='Stock':df=df.between_time('09:30','15:55')
    if df.empty:return df
    # Require a recent completed bar, not an overnight or delayed snapshot.
    if pd.Timestamp(now)-df.index[-1]>pd.Timedelta(minutes=17):return df.iloc[:0]
    return df

def load():
    if not SIGNALS.exists():return pd.DataFrame(columns=COLUMNS)
    try:
        d=pd.read_csv(SIGNALS,keep_default_na=False,dtype={'id':str})
        for c in COLUMNS:
            if c not in d:d[c]=''
        return d[COLUMNS]
    except Exception as e:
        raise RuntimeError(f'Cannot safely load historical signals: {e}')

def save(df):
    DATA.mkdir(exist_ok=True)
    tmp=SIGNALS.with_suffix('.tmp')
    df[COLUMNS].to_csv(tmp,index=False)
    tmp.replace(SIGNALS)

def scan(now=None,universe=None,provider=fetch):
    now=now or dt.datetime.now(ET)
    if now.tzinfo is None:raise ValueError('Timezone-aware now required')
    now=now.astimezone(ET)
    if not nyse_session(now.date()) or not(dt.time(9,40)<=now.time()<=dt.time(15,15)):
        print('Outside shared NYSE regular-session research window');return 0
    old=load();bucket=now.replace(minute=(now.minute//10)*10,second=0,microsecond=0)
    # Idempotence across retries; do not write multiple scans per bucket.
    if not old.empty:
        times=pd.to_datetime(old.generated_at_et,utc=True,errors='coerce').dt.tz_convert(ET)
        if (times.dt.floor('10min')==pd.Timestamp(bucket)).any():
            print('This time bucket already has Phase 2 signals');return 0
    universe=universe or [(s,'Stock',s) for s in STOCKS]+[(s,'Futures',yf_s) for s,yf_s in FUTURES.items()]
    candidates=[]
    for ticker,asset,symbol in universe:
        bars=provider(symbol)
        recent=completed(bars,now,asset)
        if len(recent)<4:continue
        # Historical metrics only use completed bars; no lookahead.
        past=bars[bars.index<=recent.index[-1]]
        ret=past['Close'].pct_change().dropna().tail(72)
        if len(ret)<12:continue
        close=recent['Close'];mom=(float(close.iloc[-1])/float(close.iloc[-4])-1)*100
        vol=float(ret.std()*100)
        historical_vol=past['Volume'].iloc[:-1].tail(72).median()
        rv=float(recent['Volume'].iloc[-1]/historical_vol) if historical_vol>0 else 0
        ema9=past['Close'].ewm(span=9,adjust=False).mean().iloc[-1]
        ema21=past['Close'].ewm(span=21,adjust=False).mean().iloc[-1]
        trend=(ema9/ema21-1)*100
        raw=0.65*mom+0.35*trend
        threshold=max(.10,.35*vol)
        score=min(100,round(30*abs(raw)/threshold+min(rv,3)*5,1))
        candidates.append(dict(ticker=ticker,asset_class=asset,source_symbol=symbol,score=score,raw=raw,threshold=threshold,volatility_pct=round(vol,4),relative_volume=round(rv,3),momentum_pct=round(mom,4),reference_price=round(float(close.iloc[-1]),5),reference_time_et=recent.index[-1].isoformat()))
    if not candidates:
        print('No fresh candidates');return 0
    board=pd.DataFrame(candidates).sort_values(['asset_class','score'],ascending=[True,False])
    DATA.mkdir(exist_ok=True);board.to_csv(RANKS,index=False)
    # Distinct class caps; do not force trades if confidence is insufficient.
    chosen=pd.concat([board[board.asset_class=='Stock'].head(6),board[board.asset_class=='Futures'].head(4)])
    rows=[]
    for _,c in chosen.iterrows():
        for minutes in [5,15,30]:
            direction='UP' if c.raw>c.threshold else 'DOWN' if c.raw< -c.threshold else 'NO TRADE'
            # Entry must be after generation, at a future five-minute bar boundary.
            entry=pd.Timestamp(now).ceil('5min')
            if entry<=pd.Timestamp(now):entry+=pd.Timedelta(minutes=5)
            if entry+pd.Timedelta(minutes=minutes)>pd.Timestamp(now).replace(hour=16,minute=0,second=0,microsecond=0):continue
            uid=f"{bucket.isoformat()}|{c.asset_class}|{c.ticker}|{minutes}"
            rows.append(dict(id=uid,generated_at_et=now.isoformat(),asset_class=c.asset_class,ticker=c.ticker,source_symbol=c.source_symbol,window_minutes=minutes,signal=direction,score=c.score,reference_price=c.reference_price,reference_time_et=c.reference_time_et,entry_time_et=entry.isoformat(),entry_price='',exit_time_et='',exit_price='',return_pct='',correct='',status='SKIPPED' if direction=='NO TRADE' else 'PENDING',source='Yahoo Finance via yfinance (indicative, potentially delayed)',setup='completed-bar momentum / EMA confirmation',volatility_pct=c.volatility_pct,relative_volume=c.relative_volume,momentum_pct=c.momentum_pct,market_alignment='not independently measured',note='Heuristic, uncalibrated; next-bar open proxy, not an executable fill'))
    if not rows:return 0
    new=pd.DataFrame(rows,columns=COLUMNS)
    save(pd.concat([old,new],ignore_index=True).drop_duplicates('id',keep='first'))
    print(f'Logged {len(new)} stock/futures window hypotheses');return len(new)

def evaluate(now=None,provider=fetch):
    now=now or dt.datetime.now(ET)
    now=now.astimezone(ET)
    log=load()
    if log.empty:return 0
    cache={};count=0
    for i,r in log.iterrows():
        if r.status!='PENDING':continue
        try:
            start=pd.Timestamp(r.entry_time_et).tz_convert(ET)
            end=start+pd.Timedelta(minutes=int(r.window_minutes))
            if pd.Timestamp(now)<end+pd.Timedelta(minutes=12):continue
            if (now.date()-start.date()).days>5:
                log.at[i,'status']='UNVERIFIABLE';continue
            sym=r.source_symbol
            if sym not in cache:cache[sym]=provider(sym)
            bars=cache[sym]
            a=bars[bars.index==start];b=bars[bars.index==end]
            if a.empty or b.empty:continue
            p=float(a.Open.iloc[0]);q=float(b.Open.iloc[0])
            if not np.isfinite(p) or not np.isfinite(q) or min(p,q)<=0:continue
            change=(q/p-1)*100
            log.at[i,'entry_price']=round(p,5);log.at[i,'exit_price']=round(q,5)
            log.at[i,'exit_time_et']=end.isoformat();log.at[i,'return_pct']=round(change,5)
            log.at[i,'correct']=str((change>0 and r.signal=='UP') or (change<0 and r.signal=='DOWN'))
            log.at[i,'status']='COMPLETE';count+=1
        except Exception as e:print('Evaluation skipped',r.get('ticker'),str(e)[:120])
    if count or (log.status=='UNVERIFIABLE').any():save(log)
    print(f'Evaluated {count} paper hypotheses');return count
