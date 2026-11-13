"""Reproducible integrated question-workflow verification. Synthetic inputs, no user database."""
import os, sys, json, tempfile, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['FOLIATRACE_PUBLIC_CORPUS_ONLY']='1'
os.environ['FOLIATRACE_OFFLINE']='1'
from fastapi.testclient import TestClient
from src.api import app as module
from src.pipeline import Pipeline
from src.graph.store import GraphStore
from src.retrieval.reranker import LocalReranker
from src.common import ROOT, digest, write_json, now

import argparse
parser=argparse.ArgumentParser(description='Verify the question workflow with real local inference and an isolated temporary database. Requires installed pinned models; never overwrites a report.')
parser.add_argument('--output', type=Path, required=True)
output=parser.parse_args().output
if output.exists():raise SystemExit('Preserve previous output; choose a new run')
checks=[];responses={}
def check(name,condition):
 checks.append({'name':name,'passed':bool(condition)})
 write_json(output,{'status':'RUNNING_OR_FAILED_PARTIAL','checks':checks,'responses':responses})
 if not condition:raise AssertionError(name)

with tempfile.TemporaryDirectory() as folder:
 p=Pipeline(store=GraphStore(Path(folder)/'review.sqlite'))
 p.client.offline=True
 module.pipeline=lambda:p
 client=TestClient(module.app)
 health=client.get('/api/health').json()
 check('public corpus mode with 415 abstracts',health['corpus_mode']=='PUBLIC_DISTRIBUTABLE_ONLY' and health['abstracts_available']==415 and health['offline'])
 raw='Camomile flowers were used in tea for digestion, not headache. Was camomile used for sleep?'
 a=client.post('/api/analyses',json={'text':raw,'source_title':'Synthetic QA: mixed source assertions','retrieval':'bm25'}).json()
 group=next(g for g in a['identity_counterfactuals'] if len(g['branches'])>1)
 ids=[b['taxon_id'] for b in group['branches'][:2]]
 run=a['run_id'];base='/api/analyses/'+run
 check('analysis preserves original source text',a['input']==raw)
 note={'question':'Which plant does this source refer to?','finding':'NOT_ESTABLISHED','reason':'The source wording leaves multiple botanical identities unresolved.','reviewer':'Automated QA fixture; not a human reviewer','source_claim_ids':[a['historical_claims'][0]['id']], 'evidence_ids':[],'next_steps':'Check the historical description and exact study species.'}
 saved=client.put(base+'/case-note',json=note)
 check('saved research conclusion before question search',saved.status_code==200)
 before=client.get(base+'/case-note').json()
 payload={'name_key':group['key'],'taxon_ids':ids,'question':'Do the two plants sold under this common name contain the same chemicals?'}
 for name in ['ordinary_chamomile','repeat_chamomile']:
  r=client.post(base+'/question-search',json=payload)
  check(name+' HTTP success',r.status_code==200)
  data=r.json();responses[name]=data
  check(name+' real model in both pools',all(b['ai_status']=='RANKED' for b in data['branches']))
  check(name+' identical input set for both rankers',all(set(b['pool_ids'])==set(b['ai_ranked_ids']) for b in data['branches']))
  check(name+' original source and question preserved',data['source_wording']==raw and data['question']==payload['question'])
  check(name+' exact abstract content fingerprints',all(digest(row['abstract'])==row['abstract_sha256'] for b in data['branches'] for row in b['ai']))
  check(name+' comparison source ranks first in German branch',next(b for b in data['branches'] if b['name']=='Matricaria chamomilla')['ai'][0]['id']=='PMC13363751')
  check(name+' public corpus unchanged after own-source analysis',client.get('/api/health').json()['abstracts_available']==415)
 first,resumed=responses['ordinary_chamomile'],responses['repeat_chamomile']
 check('repeat returns identical pools and ordering',[(b['pool_sha256'],b['ai_ranked_ids']) for b in first['branches']]==[(b['pool_sha256'],b['ai_ranked_ids']) for b in resumed['branches']])
 check('question search preserves saved conclusion',client.get(base+'/case-note').json()==before)
 packet=client.get(base+'/handoff')
 check('existing research handoff still exports',packet.status_code==200 and 'FOLIATRACE_RESEARCH_HANDOFF' in packet.text)
 mint=client.post('/api/analyses',json={'text':'Mentha piperita leaves were used for digestion.','source_title':'Synthetic QA: peppermint','retrieval':'bm25'}).json()
 mg=next(g for g in mint['identity_counterfactuals'] if g['branches'])
 mr=client.post('/api/analyses/'+mint['run_id']+'/question-search',json={'name_key':mg['key'],'taxon_ids':[mg['branches'][0]['taxon_id']],'question':'Was the oil compared with placebo in people whose blood pressure was slightly high?'})
 check('second ordinary case succeeds',mr.status_code==200)
 responses['ordinary_mint']=mr.json()
 check('second ordinary case retrieves specified trial first',mr.json()['branches'][0]['ai'][0]['id']=='PMC13105356')
 long_question=('Compare preparation, population, comparator and measured outcomes. '*10)[:500]
 hard=client.post(base+'/question-search',json={**payload,'question':long_question})
 check('demanding 500-character two-plant question succeeds',hard.status_code==200 and hard.json()['question']==long_question)
 responses['bounded_long_question']=hard.json()
 for label,body in [('cross-source taxon',{**payload,'taxon_ids':['not-in-this-source']}),('duplicate taxon',{**payload,'taxon_ids':[ids[0],ids[0]]}),('overlong question',{**payload,'question':'x'*501}),('whitespace question',{**payload,'question':' '*8})]:
  bad=client.post(base+'/question-search',json=body)
  check(label+' rejected',bad.status_code==422)
  check(label+' preserves saved work',client.get(base+'/case-note').json()==before)
 original=p.index.reranker
 try:
  p.index.reranker=LocalReranker(Path(folder)/'missing-model')
  r=client.post(base+'/question-search',json=payload)
  check('model unavailable is explicit, not disguised as AI',r.status_code==200 and all(b['ai_status']=='UNAVAILABLE' and not b['ai'] and b['keyword'] for b in r.json()['branches']))
  check('model unavailable preserves saved work',client.get(base+'/case-note').json()==before)
  responses['model_unavailable']=r.json()
 finally:p.index.reranker=original
 report={'created_at':now(),'scope':'Integrated FastAPI TestClient with real pinned ONNX inference and isolated SQLite. Synthetic task inputs; not human acceptance, expert science validation, hosted deployment, or commercial competitor comparison. Missing-model case uses a real absent model directory.','health':health,'source_sha256':digest(raw),'code_fingerprint':p.code_fingerprint,'checks':checks,'passed':sum(c['passed'] for c in checks),'total':len(checks),'responses':responses}
 write_json(output,report)
 print(json.dumps({'passed':report['passed'],'total':report['total'],'version':health['version'],'abstracts':health['abstracts_available']}),flush=True)
