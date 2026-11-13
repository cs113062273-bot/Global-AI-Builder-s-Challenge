"""Pasted text, scored: blind free-text rounds (benchmark/gold/free_text_round*.json).

Round 8: ten short texts in Albanian, Bulgarian, Turkish, Portuguese, Romanian, Spanish, Croatian,
1850s German and 1650s English, and Balkan field notes. Each round's expected genus and use per plant
were written before its one blind run and are never edited; the first run stays beside any rerun.
A round without a recorded first run records this run as its first, with this script's hash.
"""
import hashlib
import re
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, read_json, write_json
from src.graph.store import GraphStore
from src.pipeline import Pipeline



def score(p, gold):
    names = uses = names_total = uses_total = 0
    other, rows = [], {}
    for key, text in gold['texts'].items():
        # The interface's default reading, so the score is what a reviewer who pastes the text sees.
        result = p.analyze(text, source={'id': 'user-provided', 'title': key, 'url': None, 'licence': 'USER_RIGHTS_UNVERIFIED', 'context': 'Evaluation text', 'community': None}, method='bm25')
        groups = [(g['label'], [b['name'] for b in g['branches']]) for g in result['identity_counterfactuals']]
        labels = [x['label'] for c in result['historical_claims'] for x in c['conditions']]
        expected = gold['expected'][key]
        for row in expected:
            names_total += 1
            names += any(c and re.fullmatch(row['genus'], c[0].split()[0]) for _, c in groups)
            if row['use']:
                uses_total += 1
                uses += any(re.fullmatch(row['use'], label) for label in labels)
        genera = '|'.join(row['genus'] for row in expected)
        other += [[key, label, c[0]] for label, c in groups if c and not re.fullmatch(genera, c[0].split()[0])]
        rows[key] = {'language': result['language'], 'names': groups, 'uses': sorted(set(labels))}
    return {'names_leading': [names, names_total], 'uses': [uses, uses_total], 'other_leading_names': other, 'rows': rows}


def main():
    round_number = sys.argv[1] if len(sys.argv) > 1 else '8'
    path = ROOT / f'benchmark/gold/free_text_round{round_number}.json'
    gold = read_json(path)
    with tempfile.TemporaryDirectory(prefix='foliatrace-free-text-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        current = score(p, gold)
    if 'first_run' not in gold:
        gold['first_run'] = {'run_at': now(), **{k: v for k, v in current.items() if k != 'rows'}}
        gold['script_sha256_at_first_run'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        write_json(path, gold)
    report = {'created_at': now(), 'tier': gold['tier'], 'rule': gold['rule'], 'snapshot_sha256': p.snapshot, 'code_fingerprint': p.code_fingerprint, 'texts': len(gold['texts']),
              'first_run': gold['first_run'], 'current': current,
              'caveat': gold.get('caveat', 'The first run is the blind figure. A current figure that differs from it follows fixes, so it is a development figure.')}
    write_json(ROOT / ('reports/free_text_blind.json' if round_number == '8' else f'reports/free_text_blind_round{round_number}.json'), report)
    print({k: v for k, v in current.items() if k != 'rows'}, 'first run', gold['first_run'])


if __name__ == '__main__':
    main()
