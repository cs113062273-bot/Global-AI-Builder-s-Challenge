"""Compare reading proposals with frozen use-topic expectations; preserve proposals and rejection reasons.

This measures use-topic extraction, not plant resolution or clinical accuracy.
Both paths use the existing lexical topic mapping for scoring exact quotes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, write_json
from src.graph.store import GraphStore
from src.pipeline import Pipeline
from src.nlp.reader import propose
from src.nlp.assertions import eligible_conditions


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Choose a new report; previous runs cannot be overwritten')
    fixtures = []
    checksums = {}
    for name in ('product_polish', 'product_polish_holdout'):
        path = ROOT / f'benchmark/fixtures/{name}.json'
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        assert checksum == path.with_suffix('.sha256').read_text().strip()
        checksums[name] = checksum
        fixtures.extend([{**c, 'panel': name} for c in json.loads(path.read_text(encoding='utf8'))['cases']])
    rows, batches = [], []
    report = {'created_at': now(), 'scope': 'AI-authored development controls, not expert gold. Use-topic agreement only; not the original full plant-link score. LLM is a reading assistant, not a replacement resolver.',
              'scoring': 'Exact quotes are grounded in the untouched source; the existing multilingual lexical topic mapper maps quotes to expected topic IDs. Empty negative controls require no affirmed medicinal-use topics. Batches contain six independent source lines; sentence IDs retain provenance. No prompt tuning on this run.',
              'fixtures_sha256': checksums, 'rows': rows, 'batches': batches}
    with tempfile.TemporaryDirectory() as tmp:
        p = Pipeline(store=GraphStore(Path(tmp)/'runs.sqlite'))
        p.client.offline = True
        for start in range(0,len(fixtures),6):
            cases = fixtures[start:start+6]
            source, spans = '', []
            for case in cases:
                spans.append((len(source), len(source)+len(case['text'])))
                source += case['text'] + '\n'
            result = propose(source, 'claims')
            batches.append(result)
            for case, (begin,end) in zip(cases,spans):
                extracted = p.extractor.extract(case['text'])
                expected = sorted({use for _,use in case['plants']})
                rule_topics = sorted({c['id'].removeprefix('condition:') for claim in extracted['historical_claims'] for c in eligible_conditions(claim)})
                proposed = [item for item in result['items'] if begin <= item['start'] < item['end'] <= end]
                llm_topics = sorted({c['id'].removeprefix('condition:') for item in proposed if item['assertion']=='AFFIRMED_USE_WORDING'
                    for c in p.extractor.condition_rows({'text':item['quote'],'start':item['start']},extracted['language'])})
                rows.append({'panel':case['panel'],'id':case['id'],'text':case['text'],'expected':expected,'rule_topics':rule_topics,'llm_topics':llm_topics,
                             'rule_pass':rule_topics==expected,'llm_pass':llm_topics==expected,'llm_items':proposed})
                print(case['panel'],case['id'],'rule',rule_topics==expected,'llm',llm_topics==expected,flush=True)
            report['completed'] = len(rows)==len(fixtures)
            report['summary'] = {panel:{'total':sum(r['panel']==panel for r in rows),
                'rule_pass':sum(r['panel']==panel and r['rule_pass'] for r in rows),
                'llm_pass':sum(r['panel']==panel and r['llm_pass'] for r in rows)} for panel in checksums}
            write_json(args.output,report)
    print(report['summary'])


if __name__ == '__main__':
    main()
