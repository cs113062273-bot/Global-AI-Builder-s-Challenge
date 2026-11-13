"""Does the digest rediscover well-documented plant and topic findings?

Usage: evaluate_known_answers.py [dev|held_out|all|blind_cochrane] [--verbose]. Rules are tuned on
dev only. blind_cochrane scores each review's question with that review and its editions hidden.
"""
import collections
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, read_json, write_json
from src.evidence.digest import topic_digest
from src.graph.store import GraphStore
from src.ingestion.pubmed import fetch_records
from src.nlp.extract import normalize
from src.pipeline import Pipeline
from src.taxonomy.open_world import reconcile_scientific

EXACT = {'BENEFIT': {'HUMAN_FINDINGS_FAVOURABLE'}, 'NO_BENEFIT': {'HUMAN_NO_BENEFIT_REPORTED'}, 'MIXED': {'HUMAN_FINDINGS_MIXED', 'HUMAN_FINDINGS_EARLY'}}
COMPATIBLE = {'BENEFIT': {'HUMAN_FINDINGS_FAVOURABLE', 'HUMAN_FINDINGS_EARLY', 'HUMAN_FINDINGS_MIXED'}, 'NO_BENEFIT': {'HUMAN_NO_BENEFIT_REPORTED', 'HUMAN_FINDINGS_MIXED'}, 'MIXED': {'HUMAN_FINDINGS_MIXED', 'HUMAN_FINDINGS_EARLY', 'HUMAN_FINDINGS_FAVOURABLE', 'HUMAN_NO_BENEFIT_REPORTED'}}
OPPOSITE = {'BENEFIT': {'HUMAN_NO_BENEFIT_REPORTED'}, 'NO_BENEFIT': {'HUMAN_FINDINGS_FAVOURABLE'}, 'MIXED': set()}


def without_review(p, pmid):
    """The product as it stood before this review: its answer must come from other studies."""
    hidden = normalize(fetch_records(p.client, [pmid])[0]['title'])
    return SimpleNamespace(taxmap=p.taxmap, literature_size=p.literature_size, topic_studies=lambda taxon, topic: [r for r in p.topic_studies(taxon, topic) if normalize(r['paper']['title']) != hidden])


def score(p, pairs):
    by_name = {t['name']: t for t in p.taxa}
    rows, tally = [], collections.Counter()
    for pair in pairs:
        taxon = by_name.get(pair['species'])
        if not taxon:
            # The route a researcher's own text takes: reconcile the name, then read PubMed once.
            found = reconcile_scientific(p.client, pair['species'])
            taxon = p.register_taxon(found) if found else None
            by_name.update({taxon['name']: taxon} if taxon else {})
        if taxon:
            access = p.ensure_literature([taxon['id']], {taxon['id']: {pair['condition_id']}})
            tally['read_on_demand'] += bool(access['plants_read_on_demand'])
        reader = without_review(p, pair['excluded_pmid']) if pair.get('excluded_pmid') else p
        row = topic_digest(reader, taxon, pair['condition_id']) if taxon and reader.topic_studies(taxon['id'], pair['condition_id']) else None
        state = row['state'] if row else 'NOT_IN_SNAPSHOT'
        tally['pairs'] += 1
        tally['found_human_study'] += bool(row and row['human_studies'])
        tally['stated_direction'] += state in COMPATIBLE['MIXED']
        tally['compatible'] += state in COMPATIBLE[pair['expected']]
        tally['exact'] += state in EXACT[pair['expected']]
        tally['opposite'] += state in OPPOSITE[pair['expected']]
        rows.append({**pair, 'state': state, 'human_studies': row['human_studies'] if row else 0, 'favourable': row['favourable'] if row else 0, 'no_benefit': row['no_benefit'] if row else 0, 'mixed': row['mixed'] if row else 0, 'studies': row['studies'] if row else []})
    return {'tally': dict(tally), 'rates': {k: round(tally[k] / max(tally['pairs'], 1), 3) for k in ('found_human_study', 'compatible', 'exact', 'opposite')}, 'rows': rows}


def main():
    split = sys.argv[1] if len(sys.argv) > 1 else 'dev'
    panel = read_json(ROOT / ('benchmark/gold/known_answers_cochrane.json' if split == 'blind_cochrane' else 'benchmark/gold/known_answers.json'))
    pairs = [r for r in panel['pairs'] if split == 'all' or r['split'] == split]
    with tempfile.TemporaryDirectory(prefix='foliatrace-known-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        result = score(p, pairs)
    print(split, result['tally'], result['rates'])
    if '--verbose' in sys.argv:
        for row in result['rows']:
            print(row['species'], row['condition_id'][10:], row['expected'], '->', row['state'][6:], f"h={row['human_studies']} +{row['favourable']} -{row['no_benefit']} ~{row['mixed']}")
            for study in row['studies'][:5]:
                print('    ', study['year'], study['direction'], study['design'], study['title'][:90], '| C' if study['combination'] else '')
    if split == 'blind_cochrane':
        path = ROOT / 'reports/known_answers.json'
        report = read_json(path)
        report['blind_cochrane'] = {'tier': panel['tier'], 'rule': panel['rule'], 'created_at': now(), 'code_fingerprint': p.code_fingerprint, **score_subset(result, split), 'rows': [{k: v for k, v in row.items() if k != 'studies'} for row in result['rows']]}
        write_json(path, report)
    if split == 'all':
        kept = {k: v for k, v in read_json(ROOT / 'reports/known_answers.json').items() if k.startswith('blind_')}
        write_json(ROOT / 'reports/known_answers.json', {**kept, 'created_at': now(), 'code_fingerprint': p.code_fingerprint, 'tier': panel['tier'], 'by_split': {name: {k: v for k, v in score_subset(result, name).items()} for name in ('dev', 'held_out')}, 'rows': [{k: v for k, v in r.items() if k != 'studies'} for r in result['rows']]})


def score_subset(result, split):
    rows = [r for r in result['rows'] if r['split'] == split]
    n = len(rows)
    return {'pairs': n, 'found_human_study': round(sum(r['human_studies'] > 0 for r in rows) / n, 3), 'compatible': round(sum(r['state'] in COMPATIBLE[r['expected']] for r in rows) / n, 3), 'exact': round(sum(r['state'] in EXACT[r['expected']] for r in rows) / n, 3), 'opposite': round(sum(r['state'] in OPPOSITE[r['expected']] for r in rows) / n, 3)}


if __name__ == '__main__':
    main()
