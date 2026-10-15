"""Intraday paper-research runner. Calendar, session, freshness and duplication gates."""
import argparse
import datetime as dt
from pathlib import Path
import pandas as pd
from engine import FIELDS,build_signals,evaluate,now_et,market_session

DATA=Path(__file__).parent/'data'
DATA.mkdir(exist_ok=True)
LOG=DATA/'predictions.csv'
BOARD=DATA/'leaderboard.csv'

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
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['scan','evaluate','both'],default='both')
    parser.add_argument('--force',action='store_true',help='Does not bypass safety checks')
    args=parser.parse_args()
    now=now_et()
    if not market_session(now.date()):
        print('NYSE closed today: no scan or evaluation')
        return
    existing=read_log()
    if args.mode in ('both','evaluate'):
        updated=evaluate(existing,current=now)
        if not updated.equals(existing):
            updated.to_csv(LOG,index=False)
            print('Evaluated available historical paper signals')
        else: print('No signals ready for evaluation')
        existing=updated
    if args.mode not in ('both','scan'): return
    if not (dt.time(9,35)<=now.time()<=dt.time(15,20)):
        print('Outside 09:35-15:20 ET intraday scan window; no new predictions')
        return
    bucket=now.replace(minute=(now.minute//10)*10,second=0,microsecond=0)
    if not existing.empty:
        times=pd.to_datetime(existing.generated_at_et,errors='coerce',utc=True).dt.tz_convert('America/New_York')
        if ((times.dt.floor('10min')==pd.Timestamp(bucket)) & existing.run_type.astype(str).eq('LIVE_PAPER')).any():
            print('Already scanned this 10-minute bucket; skipping')
            return
    signals,board=build_signals(current=now)
    if signals.empty:
        print('No sufficiently fresh completed regular-session bars; skipping')
        return
    pd.concat([existing,signals],ignore_index=True).to_csv(LOG,index=False)
    board.to_csv(BOARD,index=False)
    print(f'Logged {len(signals)} intraday paper signals from {signals.ticker.nunique()} stocks at {now.isoformat()}')

if __name__=='__main__': main()
