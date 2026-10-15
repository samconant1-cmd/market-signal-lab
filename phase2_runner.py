"""Standalone scheduled Phase 2 runner. Does not modify legacy prediction files."""
import argparse
from phase2_engine import scan,evaluate

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['scan','evaluate','both'],default='both')
    args=p.parse_args()
    if args.mode in ('evaluate','both'):evaluate()
    if args.mode in ('scan','both'):scan()
if __name__=='__main__':main()
