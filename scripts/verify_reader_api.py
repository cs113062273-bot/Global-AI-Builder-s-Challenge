"""Exercise real local-model endpoints and saved-work boundaries, without a browser."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from src.common import ROOT, now, write_json
from src.pipeline import Pipeline
from src.graph.store import GraphStore
import src.api.app as module


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Choose a new output path')
    checks, actual = [], {}
    def check(name, passed):
        checks.append({'name': name, 'passed': bool(passed)})
        print(name, bool(passed), flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        p = Pipeline(store=GraphStore(Path(tmp)/'research.sqlite'))
        p.client.offline = True
        module.pipeline = lambda: p
        c = TestClient(module.app)
        check('local_model_available', c.get('/api/reader/status').json()['available'])
        response = c.post('/api/analyses',json={'text':'Chamomile tea is used for digestion, but not for headache. Was it used for sleep?', 'source_title':'Chamomile source-reading exercise'})
        check('analysis_works', response.status_code == 200)
        analysis = response.json()
        run = analysis['run_id']
        before = p.store.path.read_bytes()
        result = c.post(f'/api/analyses/{run}/reader',json={'kind':'claims'})
        check('real_claim_model_response', result.status_code == 200)
        actual['claims'] = result.json()
        if result.status_code == 200:
            items = result.json()['items']
            check('all_quotes_match_original', all(analysis['input'][i['start']:i['end']] == i['quote'] for i in items))
            labels = {(i['quote'].casefold(), i['assertion']) for i in items}
            check('affirmed_denied_question_split', all(pair in labels for pair in [('digestion','AFFIRMED_USE_WORDING'),('headache','NEGATED_USE'),('sleep','QUESTION_NOT_ATTESTATION')]))
        check('reading_does_not_write_database', before == p.store.path.read_bytes())
        check('paper_outside_analysis_refused', c.post(f'/api/analyses/{run}/reader',json={'kind':'pico','paper_id':'not-in-analysis'}).status_code == 404)
        check('unknown_task_refused', c.post(f'/api/analyses/{run}/reader',json={'kind':'invent'}).status_code == 422)
        check('extra_request_fields_refused', c.post(f'/api/analyses/{run}/reader',json={'kind':'claims','url':'https://example.org'}).status_code == 422)
        check('unknown_analysis_refused', c.post('/api/analyses/'+'0'*24+'/reader',json={'kind':'claims'}).status_code == 404)
        with patch.dict('os.environ', {'LOCAL_MODEL_URL':'http://127.0.0.1:1'}):
            check('unavailable_model_explicit', c.post(f'/api/analyses/{run}/reader',json={'kind':'claims'}).status_code == 503)
        # Read a real saved study, not a fabricated abstract.
        source = next(s for s in p.passages if s['title'] == 'CAMOMILE.')
        study_run = c.post('/api/analyses',json={'passage_id':source['id']}).json()
        review = next(e for e in study_run['evidence'] if set(e['study']['types']) & {'REVIEW','SYSTEMATIC_REVIEW','META_ANALYSIS'})
        check('review_not_presented_as_a_single_trial', c.post(f"/api/analyses/{study_run['run_id']}/reader",json={'kind':'pico','paper_id':review['paper']['id']}).status_code == 422)
        # Select an existing CC BY primary trial using the production reference
        # recheck path, independently of its current ranking position.
        taxon = next(t for t in p.taxa if t['name'] == 'Salvia officinalis')
        study_run = p.analyze('Salvia officinalis mouthwash was used for gingivitis.', method='bm25',
                             retained_references=[{'taxon_id':taxon['id'],'condition_id':'condition:oral_throat_care','paper_id':'PMC13203699'}])
        paper = next(e['paper'] for e in study_run['evidence'] if e['paper']['id'] == 'PMC13203699')
        check('selected_abstract_has_redistributable_rights', paper['licence'].lower() == 'cc by')
        before = p.store.path.read_bytes()
        result = c.post(f"/api/analyses/{study_run['run_id']}/reader",json={'kind':'pico','paper_id':paper['id']})
        check('real_abstract_model_response', result.status_code == 200)
        actual['pico'] = {'paper_id':paper['id'], 'title':paper['title'], 'licence':paper['licence'], 'abstract_rights':paper.get('abstract_rights'), 'abstract_sha256':__import__('hashlib').sha256(paper['abstract'].encode()).hexdigest(), 'response':result.json()}
        if result.status_code == 200:
            check('pico_quotes_match_abstract', all(paper['abstract'][i['start']:i['end']] == i['quote'] for i in result.json()['items']))
            check('pico_has_reading_items', bool(result.json()['items']))
        check('abstract_reading_does_not_write_database', before == p.store.path.read_bytes())
        packet = c.get(f"/api/analyses/{study_run['run_id']}/handoff").json()
        check('ai_proposals_not_silently_promoted_into_handoff', 'reader' not in packet['payload'])
    report = {'created_at':now(), 'scope':'Real local-model API responses; isolated research database; no browser or human verification. Quote agreement is not semantic or clinical accuracy.',
              'passed':sum(row['passed'] for row in checks),'total':len(checks),'checks':checks,'actual':actual}
    write_json(args.output, report)
    print(report['passed'], '/', report['total'])
    if report['passed'] != report['total']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
