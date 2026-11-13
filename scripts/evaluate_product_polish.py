"""Pre-run sealed product cases. Reruns never replace the original measurement."""
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, write_json
from src.graph.store import GraphStore
from src.pipeline import Pipeline


def main():
    sys.stdout.reconfigure(encoding='utf8')
    panel = sys.argv[1] if len(sys.argv) > 1 else 'product_polish'
    if panel not in {'product_polish', 'product_polish_holdout'}:
        raise ValueError('Unknown product panel')
    fixture = ROOT / f'benchmark/fixtures/{panel}.json'
    raw = fixture.read_bytes()
    sealed = fixture.with_suffix('.sha256')
    checksum = hashlib.sha256(raw).hexdigest()
    if sealed.exists():
        assert sealed.read_text().strip() == checksum, 'Frozen expectations changed'
    else:
        sealed.write_text(checksum + '\n')
    report_path = ROOT / f'reports/{panel}.json'
    previous = json.loads(report_path.read_text(encoding='utf8')) if report_path.exists() else {}
    rows = []
    with tempfile.TemporaryDirectory(prefix='foliatrace-polish-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'analysis.sqlite'))
        p.client.offline = True
        for case in json.loads(raw)['cases']:
            result = p.analyze(case['text'], source={'id':'user-provided', 'title':case['id'], 'url':None, 'licence':'USER_RIGHTS_UNVERIFIED', 'context':'Product verification', 'community':None}, method='bm25', persist=False)
            by_mention = {r['mention_id']: r['candidates'] for r in result['resolutions']}
            observed = []
            for mention in result['mentions']:
                candidates = by_mention.get(mention['id'], [])
                if not candidates:
                    continue
                uses = {c['id'].removeprefix('condition:') for claim in result['historical_claims'] if mention['id'] in claim['mention_ids'] for c in claim['conditions']}
                observed.append({'text':mention['text'], 'leading':candidates[0]['name'], 'uses':sorted(uses)})
            names = sum(any(re.fullmatch(genus, o['leading'].split()[0]) for o in observed) for genus, _ in case['plants'])
            uses = sum(any(re.fullmatch(genus, o['leading'].split()[0]) and use in o['uses'] for o in observed) for genus, use in case['plants'])
            extras = [o for o in observed if not any(re.fullmatch(genus, o['leading'].split()[0]) for genus, _ in case['plants'])]
            passed = names == uses == len(case['plants']) and not extras
            rows.append({'id':case['id'], 'regression':case.get('regression',False), 'passed':passed, 'language':result['language'], 'names':[names,len(case['plants'])], 'uses':[uses,len(case['plants'])], 'extras':extras, 'observed':observed, 'digests':result['research_digest'] if case['id'] in ('en-digitalis','en-wort') else [], 'latency_ms':result['performance']['latency_ms']})
            print(case['id'], 'PASS' if passed else 'FAIL', result['language'], observed, flush=True)
        current = {'run_at':now(), 'code_fingerprint':p.code_fingerprint, 'snapshot_sha256':p.snapshot, 'passed':sum(r['passed'] for r in rows), 'total':len(rows), 'fresh_passed':sum(r['passed'] for r in rows if not r['regression']), 'fresh_total':sum(not r['regression'] for r in rows), 'rows':rows}
    write_json(report_path, {'fixture_sha256':checksum, 'label_tier':'AI_AUTHORED_NOT_EXPERT_GOLD', 'scope':'Offline end-to-end product verification; name and use must link to the same mention. No demo score.', 'first_run':previous.get('first_run',current), 'current':current, 'caveat':'The first run is frozen. Reruns after repairs are development figures; this targeted panel is not a general accuracy estimate.'})
    print('Passed',current['passed'],'/',current['total'],flush=True)
    if current['passed'] != current['total']:
        sys.exit(1)


if __name__ == '__main__':
    main()
