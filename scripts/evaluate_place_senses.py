"""Measure geographic versus botanical name roles with frozen AI-authored cases."""
import argparse
import hashlib
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.common import ROOT,read_json,write_json,now
from src.pipeline import Pipeline

panel=ROOT/'benchmark/fixtures/place_name_senses.json'
seal=panel.with_suffix('.sha256')
checksum=hashlib.sha256(panel.read_bytes()).hexdigest()
parser=argparse.ArgumentParser(__doc__)
parser.add_argument('--seal',action='store_true')
parser.add_argument('--output',type=Path)
args=parser.parse_args()
if args.seal:
    if seal.exists():raise SystemExit('Expected answers are already sealed')
    seal.write_text(checksum+'\n',encoding='ascii')
    print('Sealed',checksum)
    raise SystemExit(0)
assert seal.read_text().strip()==checksum
if args.output is None:raise SystemExit('Choose a new output path with --output')
output=ROOT/args.output
if output.exists():raise SystemExit('Output already exists; first runs must not be overwritten')
p=Pipeline()
rows=[]
for case in read_json(panel)['cases']:
    actual=[m['text'] for m in p.extractor.extract(case['text'])['mentions']]
    passed=[x.casefold() for x in actual]==[x.casefold() for x in case['mentions']]
    rows.append({**case,'actual':actual,'passed':passed})
write_json(output,{'created_at':now(),'code_fingerprint':p.code_fingerprint,'fixture_sha256':checksum,'tier':'AI_AUTHORED_MECHANISM_CASES_NOT_EXPERT_GOLD','scope':read_json(panel)['scope'],'passed':sum(r['passed'] for r in rows),'total':len(rows),'rows':rows})
print(sum(r['passed'] for r in rows),'/',len(rows))
for r in rows:
    if not r['passed']:print(r)
