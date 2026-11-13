"""A blinded sheet a human expert can finish in twenty minutes, and the key to score it.

The sheet shows source wording only. What the product decided stays in the key, so the reviewer
judges the text, not the product. Score returned answers with scripts/score_expert_review.py.
"""
import random
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, read_json, write_json
from src.graph.store import GraphStore
from src.pipeline import Pipeline

SEED = 20261108
STATEMENTS, IDENTITIES, STUDIES = 30, 15, 15
OUT = ROOT / 'benchmark/expert_review'


def main():
    statements, identities = [], []
    with tempfile.TemporaryDirectory(prefix='foliatrace-review-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        for passage in p.passages + p.extra_passages:
            result = p.analyze(passage['title'] + '\n\n' + passage['text'], source={k: v for k, v in passage.items() if k != 'text'}, method='bm25', persist=False)
            mentions = {m['id']: m for m in result['mentions']}
            leading = [r for r in result['resolutions'] if r['candidates'] and mentions.get(r['mention_id'], {}).get('method') == 'SOURCE_HEADING_SUBJECT']
            plant = passage['title'].strip(' .').title()
            for claim in result['historical_claims']:
                if claim['conditions'] and leading:
                    statements.append({'source': passage.get('collection') or 'Culpeper 1850', 'plant': plant, 'sentence': claim['support']['text'], 'topic': claim['conditions'][0]['label'], 'product': claim['statement_role'] == 'THERAPEUTIC_USE_RECORDED'})
            for row in leading:
                if len(row['candidates']) > 1:
                    identities.append({'source': passage.get('collection') or 'Culpeper 1850', 'plant': plant, 'excerpt': passage['text'][:600], 'options': sorted(c['name'] for c in row['candidates'][:4]), 'product': row['candidates'][0]['name']})
    studies = [{'plant': r['taxon'], 'topic': r['topic'], 'finding': s['finding'], 'title': s['title'], 'product': s['direction']} for r in read_json(ROOT / 'reports/evidence_map.json')['rows'] for s in r.get('studies') or [] if s.get('finding') and s.get('direction') in ('SUPPORTS', 'CONTRADICTS', 'MIXED', 'INSUFFICIENT')]
    rng = random.Random(SEED)
    used = [s for s in statements if s['product']]
    other = [s for s in statements if not s['product']]
    chosen = rng.sample(used, STATEMENTS - 8) + rng.sample(other, 8)
    rng.shuffle(chosen)
    picks = rng.sample(identities, min(IDENTITIES, len(identities)))
    results = rng.sample(studies, STUDIES)
    items, key = [], {}
    for prefix, rows, fields in (('S', chosen, ('source', 'plant', 'sentence', 'topic')), ('N', picks, ('source', 'plant', 'excerpt', 'options')), ('R', results, ('plant', 'topic', 'title', 'finding'))):
        for number, row in enumerate(rows, 1):
            identifier = f'{prefix}{number}'
            items.append({'id': identifier, **{k: row[k] for k in fields}})
            key[identifier] = row['product']
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / 'packet.json', {'created_at': now(), 'seed': SEED, 'items': items})
    write_json(OUT / 'key.json', {'created_at': now(), 'seed': SEED, 'key': key})
    print(len(chosen), len(picks), len(results))


if __name__ == '__main__':
    main()
