"""Sealed, AI-authored mechanism cases; not an independent scientific validation."""
from __future__ import annotations

import argparse
import hashlib
import re
import tempfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.common import ROOT, now, read_json, write_json
from src.evidence.classify import classify_study, relation_to_claim
from src.graph.store import GraphStore
from src.pipeline import Pipeline

PANEL = ROOT / 'benchmark/gold/product_robustness_2026_11_04.json'
SEAL = PANEL.with_suffix('.sha256')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--seal', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    checksum = hashlib.sha256(PANEL.read_bytes()).hexdigest()
    if args.seal:
        if SEAL.exists():
            raise SystemExit('Seal already exists; expected answers cannot be silently replaced')
        SEAL.write_text(checksum + '\n', encoding='ascii')
        print('Sealed expected answers:', checksum)
        return
    if checksum != SEAL.read_text(encoding='ascii').strip():
        raise SystemExit('Expected-answer seal does not match')
    if args.output is None or args.output.exists():
        raise SystemExit('Choose a new output path; first runs must not be overwritten')
    panel = read_json(PANEL)
    rows = []
    with tempfile.TemporaryDirectory(prefix='foliatrace-robustness-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'runs.sqlite'))
        for case in panel['extraction']:
            extracted = p.extractor.extract(case['text'])
            actual = sorted(m['text'].casefold() for m in extracted['mentions'])
            expected = sorted(s.casefold() for s in case['plants'])
            # A gazetteer may store "sage leaves" as the plant's alias. Accept
            # only a trailing botanical part, keeping the raw spans for audit.
            scored = sorted(re.sub(r'\s+(?:leaves|leaf|roots?|flowers?|seeds?|bark)$', '', s) for s in actual)
            rows.append({'kind':'extraction', **case, 'actual':actual, 'scored_mentions':scored, 'passed':scored == expected, 'language':extracted.get('language')})
        for case in panel['direction']:
            abstract = 'Methods: Adults with insomnia were randomised to chamomile or ' + case.get('control','placebo') + '. ' + case['results']
            paper = {'title':'Chamomile for sleep: a randomized clinical trial', 'abstract':abstract, 'publication_types':['Randomized Controlled Trial']}
            result = relation_to_claim(paper, {}, 'condition:sleep', classify_study(paper), taxon_match='SCIENTIFIC_NAME')
            finding = result['reported_finding']
            rows.append({'kind':'direction', **case, 'abstract':abstract, 'actual':finding['direction'], 'passed':finding['direction'] == case['expected'], 'finding':finding})
        report = {'created_at':now(), 'tier':panel['tier'], 'policy':panel['policy'], 'scoring_note':'Development scorer accepts an exact expected plant followed only by a botanical part suffix (e.g. sage leaves). The first-run raw score is preserved; this corrects one span-boundary scoring error, not an extraction improvement.', 'expected_sha256':checksum, 'code_fingerprint':p.code_fingerprint, 'total':len(rows), 'passed':sum(r['passed'] for r in rows), 'rows':rows}
    write_json(args.output, report)
    print(report['passed'], '/', report['total'])
    for row in rows:
        if not row['passed']:
            print(row['kind'], row['id'], 'expected', row.get('expected',row.get('plants')), 'actual', row['actual'])


if __name__ == '__main__':
    main()
