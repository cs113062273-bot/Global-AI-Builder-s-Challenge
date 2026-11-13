"""Blind test on folklore: Folkard's Plant Lore, Legends and Lyrics (1884), Project Gutenberg 44638.

A narrative encyclopedia of legend, with no labels to score against, so agreement comes from a
third party: uses read from it are checked in Dr. Duke's records against shuffled pairs.
"""
import random
import re
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.evaluate_independent_records import ROUNDS, SEED, known, share
from src.common import ROOT, now, write_json
from src.evidence.independent_use import independent_use
from src.graph.store import GraphStore
from src.pipeline import Pipeline

ENTRY = re.compile(r'^=([A-Z][A-Z\' -]{2,})\.=--', re.M)
SAMPLE = 150
SOURCE = {'id': 'folkard-1884', 'title': 'Folkard, Plant Lore, Legends and Lyrics', 'licence': 'PUBLIC_DOMAIN', 'context': 'Folklore encyclopedia, 1884', 'url': 'https://www.gutenberg.org/ebooks/44638'}


def main():
    records = independent_use()
    with tempfile.TemporaryDirectory(prefix='foliatrace-folk-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        text, _ = p.client.get('https://www.gutenberg.org/cache/epub/44638/pg44638.txt', max_bytes=4_000_000)
        text = text.replace('\r\n', '\n')
        marks = list(ENTRY.finditer(text))
        entries = [{'heading': m[1], 'text': f'{m[1]}.\n\n' + text[m.end():following.start()][:6000]} for m, following in zip(marks, marks[1:])]
        chosen = random.Random(SEED).sample(entries, min(SAMPLE, len(entries)))
        pairs, plants_found, with_use, unnamed = set(), 0, 0, []
        for entry in chosen:
            result = p.analyze(entry['text'], source=SOURCE, method='bm25', persist=False)
            mentions = {m['id']: m for m in result['mentions']}
            leading = {r['candidates'][0]['taxon_id'] for r in result['resolutions'] if r['candidates'] and mentions[r['mention_id']]['start'] < len(entry['heading']) + 2}
            uses = [c for c in result['historical_claims'] if c['statement_role'] == 'THERAPEUTIC_USE_RECORDED' and not c.get('negated')]
            plants_found += bool(leading)
            with_use += bool(leading and uses)
            if not leading:
                unnamed.append(entry['heading'])
            pairs |= {(t, c['id'].replace('condition:', '')) for t in leading for claim in uses for c in claim['conditions']}
            print(entry['heading'], len(leading), len(uses), flush=True)
    pairs = sorted(pair for pair in pairs if pair[0] in records.by_taxon)
    observed = share(records, pairs)
    rng = random.Random(SEED)
    plants, topics = [t for t, _ in pairs], [c for _, c in pairs]
    null = []
    for _ in range(ROUNDS):
        rng.shuffle(topics)
        null.append(share(records, list(zip(plants, topics))))
    expected = sum(null) / ROUNDS
    report = {'created_at': now(), 'tier': 'BLIND_BOOK_AGAINST_THIRD_PARTY_RECORDS', 'gutenberg': 44638, 'scope': 'One run on frozen rules; only the entry layout was seen. Agreement means a person recorded the same plant and topic. It does not mean the use works.', 'entries': len(chosen), 'heading_plant_found': round(plants_found / max(len(chosen), 1), 3), 'entries_with_use': round(with_use / max(len(chosen), 1), 3), 'pairs': len(pairs), 'agreement': round(observed, 3), 'agreement_shuffled_mean': round(expected, 3), 'fold_enrichment': round(observed / expected, 2) if expected else None, 'permutation_p': round((sum(n >= observed for n in null) + 1) / (ROUNDS + 1), 5), 'unresolved_headings': unnamed[:30]}
    write_json(ROOT / 'reports/folklore_blind.json', report)
    print({k: v for k, v in report.items() if k != 'unresolved_headings'})


if __name__ == '__main__':
    main()
