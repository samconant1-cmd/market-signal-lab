"""Scheduled paper-signal runner. Never bypass safety gates in manual mode."""
import argparse
from pathlib import Path
import pandas as pd
from engine import FIELDS,build_signals,evaluate,now_et,market_session
from market_context import overnight_snapshot

DATA=Path(__file__).parent/'data';DATA.mkdir(exist_ok=True)
LOG=DATA/'predictions.csv';BOARD=DATA/'leaderboard.csv';CONTEXT=DATA/'overnight_context.csv'

def read_log():
    if LOG.exists():
        try:
            df=pd.read_csv(LOG,keep_default_na=False,dtype={'run_id':str})
            for col in FIELDS:
                if col not in df.columns: df[col]=''
            return df[FIELDS]
        except Exception as exc: print('Cannot read predictions:',exc)
    return pd.DataFrame(columns=FIELDS)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=['scan','evaluate'],required=True)
    p.add_argument('--force',action='store_true',help='Deprecated: does not bypass trading-calendar or freshness checks')
    a=p.parse_args()
    now=now_et()
    if not market_session(now.date()):
        print('NYSE closed today: no scan or evaluation');return
    if a.mode=='scan':
        if not (now.hour==9 and 20<=now.minute<30):
            print('Outside 09:20-09:29 ET scan window; no predictions saved');return
        existing=read_log()
        day=now.date().isoformat()
        if not existing.empty and existing.generated_at_et.astype(str).str.startswith(day).any():
            print('Already scanned today; no duplicate');return
        signals,board=build_signals(current=now)
        if signals.empty:
            print('No fresh premarket data: skipping predictions');return
        pd.concat([existing,signals],ignore_index=True).to_csv(LOG,index=False)
        board.to_csv(BOARD,index=False)
        snapshot=overnight_snapshot(now)
        if not snapshot.empty: snapshot.to_csv(CONTEXT,index=False)
        print(f'Logged {len(signals)} signals from {signals.ticker.nunique()} tickers; fresh premarket timestamps verified')
    else:
        old=read_log();new=evaluate(old)
        if not new.equals(old):
            new.to_csv(LOG,index=False);print('Results updated')
        else: print('No results ready')

if __name__=='__main__': main()
