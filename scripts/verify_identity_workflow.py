"""Check a frozen compound source-reading task with real local neural ranking."""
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
from src.common import ROOT, digest, now, read_json, write_json
from src.graph.store import GraphStore
from src.pipeline import Pipeline

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
output = parser.parse_args().output
if output.exists():
    raise SystemExit('Preserve earlier results; select a new output')
path = ROOT / 'benchmark/gold/identity_workflow_protocol.json'
protocol = read_json(path)
checks = []
report = {'status': 'RUNNING_OR_FAILED_PARTIAL', 'created_at': now(), 'protocol': protocol,
          'protocol_sha256': digest(path.read_bytes()), 'checks': checks}

def check(name, passed):
    checks.append({'name': name, 'passed': bool(passed)})
    write_json(output, report)
    if not passed:
        raise AssertionError(name)

with tempfile.TemporaryDirectory() as folder:
    p = Pipeline(store=GraphStore(Path(folder) / 'isolated.sqlite'))
    module.pipeline = lambda: p
    client = TestClient(module.app)
    result = client.post('/api/analyses', json={'text': protocol['text'], 'source_title': 'Synthetic compound identity task', 'retrieval': 'bm25'})
    check('compound source analysis succeeds', result.status_code == 200)
    source = result.json()
    report['source_observations'] = source
    check('source wording is unchanged', source['input'] == protocol['text'])
    for expected in protocol['assertions']:
        claims = [c for c in source['historical_claims'] if expected['contains'] in c['support']['text']]
        check(expected['state'] + ': ' + expected['contains'], bool(claims) and any(any(condition.get('source_assertion') == expected['state'] for condition in c['conditions']) for c in claims))
    check('source assertions have exact original offsets', all(source['input'][c['support']['start']:c['support']['end']] == c['support']['text'] for c in source['historical_claims']))
    check('denial and question do not generate affirmative-use evidence', bool(source['evidence']) and all(e['condition_id'] == protocol['expected_evidence_topic'] for e in source['evidence']))
    forbidden = {c['id'] for c in source['historical_claims'] if any(s.get('source_assertion') in ('NEGATED_USE', 'QUESTION_NOT_ATTESTATION') for s in c['conditions'])}
    forbidden_text = {c['support']['text'] for c in source['historical_claims'] if c['id'] in forbidden}
    check('study links do not borrow denied or questioned source wording', all(context['support']['text'] not in forbidden_text for e in source['evidence'] for context in e['historical_contexts']))
    group = next(g for g in source['identity_counterfactuals'] if set(protocol['candidate_names']) <= {b['name'] for b in g['branches']})
    check('the common name retains both botanical identity hypotheses', len(group['branches']) >= 2)
    ids = [next(b['taxon_id'] for b in group['branches'] if b['name'] == name) for name in protocol['candidate_names']]
    base = '/api/analyses/' + source['run_id']
    draft = {'question': 'Which studies are appropriate for this historical source?',
             'finding': 'NOT_ESTABLISHED', 'reason': 'Synthetic QA: botanical identity remains unresolved.',
             'reviewer': 'Automated compound-task fixture; not a human review',
             'source_claim_ids': [c['id'] for c in source['historical_claims'] if 'Camomile flowers' in c['support']['text']],
             'evidence_ids': [], 'next_steps': 'Compare the candidate species.'}
    check('a source-quoted research conclusion saves', client.put(base + '/case-note', json=draft).status_code == 200)
    note = client.get(base + '/case-note').json()
    body = {'question': protocol['question'], 'name_key': group['key'], 'taxon_ids': ids}
    first_response = client.post(base + '/question-search', json=body)
    check('two-hypothesis research question succeeds', first_response.status_code == 200)
    first = first_response.json()
    report['question_observations'] = first
    check('both branches run the real local model', all(b['ai_status'] == 'RANKED' for b in first['branches']))
    check('each branch compares the identical AI and keyword input pool', all(set(b['pool_ids']) == set(b['ai_ranked_ids']) for b in first['branches']))
    scientific = next(b for b in first['branches'] if b['name'] == protocol['seed_taxon'])
    check('the prespecified chemical-comparison source has the expected neural rank', scientific['ai_ranked_ids'].index(protocol['seed_publication']) + 1 == protocol['expected_seed_rank'])
    check('abstracts match stored sources and their fingerprints', all(row['abstract'] == p.papermap[row['id']]['abstract'] and digest(row['abstract']) == row['abstract_sha256'] for branch in first['branches'] for row in branch['ai']))
    check('asking a new question does not rewrite the source', first['source_wording'] == protocol['text'])
    after = client.get(base).json()
    check('the question does not change historical assertions', after['historical_claims'] == source['historical_claims'])
    check('the question does not change source-bound evidence', after['evidence'] == source['evidence'])
    check('the question preserves the saved conclusion exactly', client.get(base + '/case-note').json() == note)
    repeat = client.post(base + '/question-search', json=body).json()
    check('repeat keeps both bounded pools and rankings', [(b['pool_sha256'], b['ai_ranked_ids']) for b in repeat['branches']] == [(b['pool_sha256'], b['ai_ranked_ids']) for b in first['branches']])
    exported = client.get('/api/exports/' + source['run_id'], params={'format': 'json'})
    check('the full research record exports', exported.status_code == 200)
    check('export keeps the literal source and all source assertion offsets', exported.json()['input'] == protocol['text'] and exported.json()['historical_claims'] == source['historical_claims'])
    check('export keeps the saved conclusion', exported.json()['case_note']['reason'] == draft['reason'])
    check('the active response satisfies all provenance checks', bool(AnalysisRecord.model_validate(after)))
    check('public corpus remains 415 abstracts with no network calls', client.get('/api/health').json()['abstracts_available'] == 415 and p.client.stats['requests'] == 0)
    report.update(status='COMPLETE', version=client.get('/api/health').json()['version'], code_fingerprint=p.code_fingerprint, passed=len(checks), total=len(checks))
    write_json(output, report)
    print(json.dumps({'version': report['version'], 'passed': len(checks), 'total': len(checks)}))
