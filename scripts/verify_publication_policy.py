"""Exercise publication exclusions across active views and archived researcher work.

Retraction flags and withdrawal identifiers are explicitly injected into an
isolated Pipeline. They do not assert a real-world retraction or alter data files.
"""
import argparse
import copy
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
from src.common import digest, now, write_json
from src.graph.store import GraphStore
from src.pipeline import Pipeline

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
output = parser.parse_args().output
if output.exists():
    raise SystemExit('Preserve previous evidence; choose a new output')
protocol = {
    'text': 'Matricaria chamomilla flowers were used for sleep and digestion.',
    'source_title': 'Synthetic publication-policy regression', 'retrieval': 'bm25',
    'target': 'PMC12693992',
    'requirements': ['withdrawn publication absent from all active evidence and graph views',
                     'source endpoint refuses access; public search excludes the publication',
                     'original saved source, analysis and conclusion remain unchanged',
                     'new analysis fills available reading slots from active records',
                     'question search and source-bound identity remain usable'],
}
checks = []
report = {'created_at': now(), 'status': 'RUNNING_OR_FAILED_PARTIAL', 'protocol': protocol,
          'protocol_sha256': digest(json.dumps(protocol, sort_keys=True)),
          'scope': __doc__, 'checks': checks}

def check(name, passed):
    checks.append({'name': name, 'passed': bool(passed)})
    write_json(output, report)
    if not passed:
        raise AssertionError(name)

with tempfile.TemporaryDirectory() as folder:
    p = Pipeline(store=GraphStore(Path(folder) / 'isolated.sqlite'))
    module.pipeline = lambda: p
    client = TestClient(module.app)
    response = client.post('/api/analyses', json={k: protocol[k] for k in ('text', 'source_title', 'retrieval')})
    check('initial source analysis succeeds', response.status_code == 200)
    original = response.json()
    run, target = original['run_id'], protocol['target']
    base = '/api/analyses/' + run
    target_evidence = next(e for e in original['evidence'] if e['paper']['id'] == target)
    check('fixed target exists in the ordinary analysis', bool(target_evidence))
    draft = {'question': 'Which studies can be cited for this source?', 'finding': 'NOT_ESTABLISHED',
             'reason': 'Automated regression fixture: retain the decision when a citation becomes unavailable.',
             'reviewer': 'Automated QA; not a human review',
             'source_claim_ids': [c['id'] for c in original['historical_claims']],
             'evidence_ids': [target_evidence['id']], 'next_steps': 'Recheck study status.'}
    saved = client.put(base + '/case-note', json=draft)
    check('conclusion with the fixed study reference saves', saved.status_code == 200)
    saved_note = copy.deepcopy(p.store.case_note_record(original))
    stored_analysis = copy.deepcopy(p.store.get(run))
    taxon_id = target_evidence['taxon_id']
    topic = target_evidence['condition_id']
    p.topic_studies(taxon_id, topic)  # Populate cache before the policy changes.
    original_flag = p.papermap[target].get('retracted')
    try:
        p.papermap[target]['retracted'] = True
        report['injected_policy'] = {'kind': 'stored_retraction_flag', 'paper_id': target}
        status = client.get('/api/publications/status').json()
        check('publication-status endpoint excludes the injected flag', target in status['excluded_ids'])
        current = client.get(base)
        check('saved analysis remains readable under current exclusions', current.status_code == 200)
        current = current.json()
        fixture = output.with_name(output.stem + '_browser_fixture.json')
        if fixture.exists():
            raise AssertionError('Preserve earlier browser fixtures; choose a new output')
        write_json(fixture, {'scope': 'Actual isolated backend response under an injected retraction flag; synthetic research note. Intended for an explicitly intercepted browser-response test.', 'response': current})
        check('saved evidence removes the retracted publication', all(e['paper']['id'] != target for e in current['evidence']))
        check('source text and historical statements stay unchanged', current['input'] == original['input'] and current['historical_claims'] == original['historical_claims'])
        check('removed evidence is explicitly identified', target_evidence['id'] in current['publication_status']['removed_evidence_ids'])
        check('derived summaries are explicitly marked refreshed', current['publication_status']['derived_summaries_refreshed'])
        check('cached topic readings do not keep the excluded publication', all(r['paper']['id'] != target for r in p.topic_studies(taxon_id, topic)))
        check('plant overview excludes the current flag', all(row['id'] != target for item in current['plant_literature'].values() for row in item['leading']))
        check('digest references exclude the current flag', all((item.get('best_study') or {}).get('paper_id') != target and all(s['paper_id'] != target for s in item.get('studies', [])) and target not in (item.get('assessment_basis') or {}).get('paper_ids', []) for item in current['research_digest']))
        check('curated reading sets exclude the current flag', all(study['publication']['id'] != target for item in current['study_reading_sets'] for study in item['studies']))
        check('saved conclusion wording is retained', current['case_note']['reason'] == draft['reason'])
        check('withdrawn conclusion reference is marked unmatched', bool(current['case_note']['unmatched_study_references']))
        check('stored conclusion is byte-equivalent to its prior object', p.store.case_note_record(original) == saved_note)
        check('stored analysis is not rewritten by the overlay', p.store.get(run) == stored_analysis)
        check('direct publication endpoint returns 410', client.get('/api/sources/' + target).status_code == 410)
        check('citation verification refuses the excluded record before network access', client.get('/api/citations/' + target + '/verify-live').status_code == 410)
        for format in ('json', 'csv'):
            atlas = client.get('/api/research/evidence-map', params={'format': format})
            check(format + ' atlas withholds unrebuilt summaries after exclusion', atlas.status_code == 503)
        check('general publication search excludes the current flag', all(row['id'] != target for row in p.search(p.papermap[target]['title'], kind='Publication')))
        graph = client.get('/api/graph/' + run, params={'limit': 300}).json()
        check('graph neighborhood excludes the current flag', all(n['id'] != target for n in graph['nodes']) and all(target not in (e['subject'], e['object']) for e in graph['edges']))
        for format in ['json', 'graph', 'csv', 'bibtex', 'brief']:
            exported = client.get('/api/exports/' + run, params={'format': format})
            check(format + ' export remains available', exported.status_code == 200)
            if format == 'json':
                check('JSON active evidence excludes target while preserving archived note', all(e['paper']['id'] != target for e in exported.json()['evidence']) and exported.json()['case_note']['reason'] == draft['reason'])
            elif format == 'graph':
                check('graph export excludes target publication node', all(n['id'] != target for n in exported.json()['graph']['nodes']))
            elif format in ('csv', 'bibtex'):
                check(format + ' evidence export excludes target title', p.papermap[target]['title'] not in exported.text)
        group = next(g for g in current['identity_counterfactuals'] if any(b['taxon_id'] == taxon_id for b in g['branches']))
        question = client.post(base + '/question-search', json={'name_key': group['key'], 'taxon_ids': [taxon_id], 'question': 'What was studied for sleep and digestion?'})
        check('real local-model question search remains usable', question.status_code == 200 and question.json()['branches'][0]['ai_status'] == 'RANKED')
        check('question pool excludes the same retracted publication', target not in question.json()['branches'][0]['pool_ids'])
        fresh = client.post('/api/analyses', json={k: protocol[k] for k in ('text', 'source_title', 'retrieval')}).json()
        check('policy change invalidates the analysis cache', fresh['run_id'] != run)
        check('new analysis excludes the flag before evidence selection', all(e['paper']['id'] != target for e in fresh['evidence']))
        active_count = len(p.index.search(p.taxmap[taxon_id], topic, method='bm25', limit=4))
        check('active alternatives refill the bounded retrieval slots', sum(e['taxon_id'] == taxon_id and e['condition_id'] == topic for e in fresh['evidence']) == active_count)
        check('new analysis retains the existing saved conclusion', fresh['case_note']['reason'] == draft['reason'])
        report['observed'] = {'original_evidence_count': len(original['evidence']), 'active_saved_evidence_count': len(current['evidence']), 'fresh_evidence_count': len(fresh['evidence']), 'removed_evidence_ids': current['publication_status']['removed_evidence_ids'], 'original_run': run, 'fresh_run': fresh['run_id']}
    finally:
        if original_flag is None:
            p.papermap[target].pop('retracted', None)
        else:
            p.papermap[target]['retracted'] = original_flag
    check('removing the injected flag restores the unmodified saved view', client.get(base).json()['evidence'] == original['evidence'])
    check('topic cache changes with the publication policy', any(r['paper']['id'] == target for r in p.topic_studies(taxon_id, topic)))
    # Exact identifier withdrawal is a distinct representation of the same policy.
    original_withdrawn = p.withdrawn
    p.withdrawn = lambda: {p.papermap[target].get('doi') or target}
    try:
        alias_view = client.get(base).json()
        check('identifier withdrawal also suppresses saved studies', all(e['paper']['id'] != target for e in alias_view['evidence']))
        check('identifier withdrawal also suppresses the source endpoint', client.get('/api/sources/' + target).status_code == 410)
        check('identifier withdrawal also clears cached topic readings', all(r['paper']['id'] != target for r in p.topic_studies(taxon_id, topic)))
    finally:
        p.withdrawn = original_withdrawn
    report.update(status='COMPLETE', version=client.get('/api/health').json()['version'], code_fingerprint=p.code_fingerprint, passed=len(checks), total=len(checks))
    write_json(output, report)
    print(json.dumps({'version': report['version'], 'passed': len(checks), 'total': len(checks)}))
