"""Verify stored-source quotation integrity and current publication exclusions.

Uses an isolated database and bundled public abstracts. Does not measure clinical
truth, extraction recall, expert agreement, or end-user effectiveness.
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ['FOLIATRACE_PUBLIC_CORPUS_ONLY'] = '1'
os.environ['FOLIATRACE_OFFLINE'] = '1'
from fastapi.testclient import TestClient
from src.api import app as module
from src.api.contracts import AnalysisRecord
from src.common import now, write_json
from src.evidence.classify import classify_study, relation_to_claim
from src.evidence.comparability import comparability
from src.evidence.context import scope_study_preparation
from src.evidence.question_provenance import check_spans, validate_checks
from src.graph.store import GraphStore
from src.pipeline import Pipeline

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
if args.output.exists(): raise SystemExit('Keep earlier reports; choose a new output')
checks, readings, quotes = [], [], 0

def check(name, passed):
    checks.append({'name': name, 'passed': bool(passed)})
    if not passed: raise AssertionError(name)

with tempfile.TemporaryDirectory() as folder:
    p = Pipeline(store=GraphStore(Path(folder) / 'isolated.sqlite'))
    module.pipeline = lambda: p
    client = TestClient(module.app)
    plants = ['Matricaria chamomilla', 'Chamaemelum nobile', 'Mentha piperita', 'Salvia officinalis', 'Tanacetum parthenium', 'Thymus vulgaris', 'Calendula officinalis']
    for name in plants:
        taxa = [t for t in p.taxa if t['name'] == name]
        check(name + ' present in pinned taxonomy', bool(taxa))
        taxon = taxa[0]
        for position, kind in p.index.documents_naming(taxon).items():
            paper = p.index.papers[position]
            if not paper.get('abstract'): continue
            study = scope_study_preparation(paper, taxon, classify_study(paper))
            relation = relation_to_claim(paper, taxon, 'condition:digestive_symptoms', study, taxon_match=kind, known_genera=p.scientific_genera)
            screen = comparability(paper, taxon, 'condition:digestive_symptoms', study, relation, kind, [])
            validate_checks(paper, screen)
            count = sum(len(check_spans(c)) for c in screen['checks'])
            quotes += count
            readings.append({'taxon': name, 'paper_id': paper['id'], 'quotes_checked': count})
    check('all stored-source screening quotes are grounded', quotes > 100)
    a = client.post('/api/analyses', json={'passage_id': p.passages[0]['id'], 'retrieval': 'bm25'})
    check('real analysis passes API response contract', a.status_code == 200)
    AnalysisRecord.model_validate(a.json())
    raw = 'Camomile flowers were used in tea for digestion.'
    a = client.post('/api/analyses', json={'text': raw, 'source_title': 'Automated integrity fixture', 'retrieval': 'bm25'}).json()
    group = next(g for g in a['identity_counterfactuals'] if len(g['branches']) > 1)
    body = {'name_key': group['key'], 'taxon_ids': [b['taxon_id'] for b in group['branches'][:2]], 'question': 'Do these plants contain the same chemicals?'}
    url = '/api/analyses/' + a['run_id'] + '/question-search'
    original = client.post(url, json=body).json()
    target = original['branches'][0]['ai'][0]['id']
    before_policy = client.get('/api/publications/status').json()['policy_sha256']
    p.withdrawn = lambda: {target}
    check('current status endpoint exposes new local withdrawal', target in client.get('/api/publications/status').json()['excluded_ids'])
    check('status fingerprint changes after withdrawal', before_policy != client.get('/api/publications/status').json()['policy_sha256'])
    active = client.post(url, json=body)
    check('question API remains usable after withdrawal', active.status_code == 200)
    pools = [pool for b in active.json()['branches'] for pool in (b, b['unconfirmed_name_leads'])]
    check('withdrawal excluded from all keyword and AI pools', all(target not in pool['pool_ids'] + pool['ai_ranked_ids'] for pool in pools))
    report = {'created_at': now(), 'scope': __doc__, 'code_fingerprint': p.code_fingerprint,
              'snapshot_sha256': p.snapshot, 'corpus_mode': 'PUBLIC_DISTRIBUTABLE_ONLY',
              'checks': checks, 'passed': sum(c['passed'] for c in checks), 'total': len(checks),
              'source_quotes_checked': quotes, 'candidate_publication_readings': readings,
              'withdrawal_fixture_id': target}
    write_json(args.output, report)
    print(json.dumps({'checks': len(checks), 'quotes_checked': quotes, 'readings': len(readings)}))
