"""Explicit local source-withdrawal control; never invoked automatically."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.common import ROOT,now,read_json,write_json
parser=argparse.ArgumentParser();parser.add_argument('source_id');parser.add_argument('--reason',required=True);args=parser.parse_args()
path=ROOT/'data/withdrawals.json';value=read_json(path)
value['withdrawn_source_ids']=sorted(set(value['withdrawn_source_ids'])|{args.source_id});value['updated_at']=now();value['last_reason']=args.reason
write_json(path,value)
print('Suppressed active source:',args.source_id,'— rebuild/redeploy any recorded hosted views.')
