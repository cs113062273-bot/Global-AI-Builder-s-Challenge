"""Concordance of the materialized research-map cohort with Duke's database.

The gold here was compiled by a person, not by this project: Dr. Duke's ethnobotanical records.
Each plant-and-topic pair read from the books is looked up there, then compared with pairs built by
shuffling topics across the same plants, which keeps each plant's documentation and each topic's
frequency. Duke also supplies ranking features, so this is not held-out validation.
Statements filed as context are scored separately as a diagnostic control.
"""
import random
import sys
import tempfile
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, write_json, read_json, digest
from src.evidence.independent_use import independent_use
from src.graph.store import GraphStore
from src.pipeline import Pipeline
from src.evidence.map_support import statement_subjects

ROUNDS, SEED = 10000, 20261102
# Books Duke may have read for the same claim would make agreement circular.
SAME_SOURCE = ('culpeper', 'fernie')


@lru_cache(maxsize=100000)
def known(records, taxon_id, topic):
    row = records.by_taxon.get(taxon_id)
    return [r for r in (row or {}).get('topics', {}).get(topic, ()) if not any(s in r[3].casefold() for s in SAME_SOURCE)]


def share(records, pairs):
    return sum(bool(known(records, t, c)) for t, c in pairs) / max(len(pairs), 1)


def signal_test(pairs, has_signal):
    """The same shuffle for a signal the ranking relies on: does it track what books report?"""
    rng = random.Random(SEED)
    plants, topics = [t for t, _ in pairs], [c for _, c in pairs]
    has_signal = lru_cache(maxsize=None)(has_signal)
    observed = sum(has_signal(t, c) for t, c in pairs) / max(len(pairs), 1)
    null = []
    for _ in range(ROUNDS // 5):
        rng.shuffle(topics)
        null.append(sum(has_signal(t, c) for t, c in zip(plants, topics)) / max(len(pairs), 1))
    expected = sum(null) / len(null)
    return {'observed': round(observed, 3), 'shuffled_mean': round(expected, 3), 'fold_enrichment': round(observed / expected, 2) if expected else None, 'permutation_p': round((sum(n >= observed for n in null) + 1) / (len(null) + 1), 4)}


def main():
    records = independent_use()
    map_path = ROOT / 'reports/evidence_map.json'
    mapping = read_json(map_path)
    used, context, uncertain = set(), set(), set()
    with tempfile.TemporaryDirectory(prefix='foliatrace-duke-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        if mapping.get('code_fingerprint') != p.code_fingerprint:
            raise SystemExit('Build the current research map before measuring its concordance.')
        # This task evaluates historical extraction and identity, not modern
        # outcome reading. Skip modern retrieval while reading the context control.
        p.index.search = lambda *args, **kwargs: []
        p.plant_literature = lambda *args, **kwargs: {}
        for passage in p.passages + p.extra_passages:
            result = p.analyze(passage['title'] + '\n\n' + passage['text'], source={k: v for k, v in passage.items() if k != 'text'}, method='bm25', persist=False)
            for claim in result['historical_claims']:
                bucket = used if claim['statement_role'] == 'THERAPEUTIC_USE_RECORDED' and not claim.get('negated') and claim.get('practice') not in ('RITUAL_OR_AMULET','NON_PLANT_REMEDY') else context if claim['statement_role'] == 'CONTEXT_ONLY_OR_UNCLEAR' else None
                if bucket is not None:
                    for taxon, support in statement_subjects(claim, result).items():
                        (bucket if support['eligible_for_priority'] else uncertain).update((taxon,c['id'].replace('condition:','')) for c in claim['conditions'])
    source_reading_used = used
    # The report and displayed map must describe the exact same conditional
    # identity cohort, not separately sampled leading hypotheses.
    used = {(r['taxon_id'], r['condition_id'].replace('condition:', '')) for r in mapping['rows'] if r['direct_statements'] and r['taxon_id'] in records.by_taxon}
    in_database = {t for t, _ in used | context if t in records.by_taxon}
    used = sorted(pair for pair in used if pair[0] in in_database)
    context = sorted(pair for pair in context - set(used) if pair[0] in in_database)
    observed = share(records, used)
    rng = random.Random(SEED)
    plants, topics = [t for t, _ in used], [c for _, c in used]
    null = []
    for _ in range(ROUNDS):
        rng.shuffle(topics)
        null.append(share(records, list(zip(plants, topics))))
    expected = sum(null) / ROUNDS
    by_topic = defaultdict(lambda: [0, 0])
    for taxon, topic in used:
        by_topic[topic][0] += bool(known(records, taxon, topic))
        by_topic[topic][1] += 1
    names = {row['id']: row['name'] for row in records.by_taxon.values()}
    constituents = signal_test(used, lambda t, c: bool(records.constituents({'id': t}, c)))
    relatives = signal_test(used, lambda t, c: bool(records.relatives({'name': names[t]}, c)))
    report = {'created_at': now(), 'code_fingerprint': p.code_fingerprint, 'reference': records.citation, 'constituent_signal': constituents, 'related_species_signal': relatives, 'tier': 'THIRD_PARTY_EXPERT_DATABASE_REPORTED_USES', 'scope': "Agreement means a person compiled the same plant and topic independently of this project. It does not mean the use works, and a missing record is not a mistake: the database is incomplete.", 'plants': len(in_database), 'pairs_read_as_use': len(used), 'agreement_read_as_use': round(observed, 3), 'agreement_shuffled_mean': round(expected, 3), 'fold_enrichment': round(observed / expected, 2), 'permutations': ROUNDS, 'permutation_p': round((sum(n >= observed for n in null) + 1) / (ROUNDS + 1), 5), 'pairs_read_as_context_only': len(context), 'agreement_read_as_context_only': round(share(records, context), 3), 'excluded_reference_words': SAME_SOURCE, 'by_topic': {t: {'pairs': n, 'agreement': round(k / n, 3)} for t, (k, n) in sorted(by_topic.items(), key=lambda x: -x[1][1])}}
    report['attribution_policy'] = 'Statement-linked primary heading candidates. Only explicit single-plant or single-heading links enter use/context agreement; uncertain links and ritual/non-plant practices do not count as medicinal-use support. This policy supersedes the earlier chapter-wide Cartesian pairing; earlier reports remain archived.'
    report['uncertain_pairs_excluded'] = len(uncertain - set(used) - set(context))
    report['cohort'] = {'source':'reports/evidence_map.json','sha256':digest(map_path.read_bytes()),'pairs':[[t,c] for t,c in used],'source_reading_pair_count':len({(t,c) for t,c in source_reading_used if t in records.by_taxon})}
    report['scope'] += ' Duke names and recorded uses also inform candidate ranking. This is conditional database concordance, not held-out accuracy or independent validation. The primary cohort is pinned to the displayed map; the context control reads historical extraction without modern literature retrieval.'
    report['tier'] = 'EXTERNAL_DATABASE_CONCORDANCE_NOT_HELD_OUT'
    report['evaluator_sha256'] = digest(Path(__file__).read_bytes())
    write_json(ROOT / 'reports/independent_records.json', report)
    print({k: v for k, v in report.items() if k not in ('by_topic', 'scope', 'reference')})


if __name__ == '__main__':
    main()
