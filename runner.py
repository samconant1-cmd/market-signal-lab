import argparse
from pathlib import Path
import pandas as pd
from engine import FIELDS,build_signals,evaluate,now_et

DATA=Path(__file__).parent/'data'; DATA.mkdir(exist_ok=True)
LOG=DATA/'predictions.csv'; BOARD=DATA/'leaderboard.csv'

def read_log():
    if LOG.exists():
        try: return pd.read_csv(LOG,keep_default_na=False,dtype={'run_id':str})
        except Exception: pass
    return pd.DataFrame(columns=FIELDS)

p=argparse.ArgumentParser();p.add_argument('--mode',choices=['scan','evaluate'],required=True);p.add_argument('--force',action='store_true',help='Manual testing outside normal time');a=p.parse_args()
now=now_et()
if not a.force and now.weekday()>=5: print('Market weekend: skipped');quit()
if a.mode=='scan':
    if not a.force and not (now.hour==9 and 15<=now.minute<=35): print('Outside morning scan window: skipped');quit()
    signals,board=build_signals()
    if signals.empty: print('No data: nothing written');quit()
    existing=read_log()
    # One morning run per calendar day; avoids duplicate signals if Actions reruns.
    if not existing.empty and 'generated_at_et' in existing:
        day=now.date().isoformat()
        if existing['generated_at_et'].astype(str).str.startswith(day).any() and not a.force:
            print('Already scanned today');quit()
    pd.concat([existing,signals],ignore_index=True).to_csv(LOG,index=False)
    board.to_csv(BOARD,index=False)
    print(f'Logged {len(signals)} signals from {signals.ticker.nunique()} tickers')
else:
    old=read_log();new=evaluate(old)
    if not new.equals(old): new.to_csv(LOG,index=False);print('Results updated')
    else: print('No results ready')
