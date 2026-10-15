"""Indicative overnight context. Yahoo Finance is not a guaranteed live feed."""
from datetime import timedelta
import pandas as pd
import yfinance as yf

ASSETS = {'Nikkei 225':'^N225','KOSPI':'^KS11','Taiwan TAIEX':'^TWII','Nasdaq futures':'NQ=F','S&P futures':'ES=F'}

def overnight_snapshot(as_of):
    rows=[]
    for label,symbol in ASSETS.items():
        try:
            d=yf.Ticker(symbol).history(period='7d',interval='1d',auto_adjust=True)
            if d is None or len(d)<2: continue
            # Daily bars are indicative; their close timestamps may be ambiguous.
            d=d.dropna(subset=['Close'])
            if len(d)<2: continue
            rows.append({'market':label,'symbol':symbol,'last_daily_change_pct':round((float(d['Close'].iloc[-1])/float(d['Close'].iloc[-2])-1)*100,3),'note':'Indicative daily change; not a verified 9:25 ET quote'})
        except Exception: pass
    return pd.DataFrame(rows)
