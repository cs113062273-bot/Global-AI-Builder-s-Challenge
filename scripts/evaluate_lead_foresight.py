"""Retrospective source-only time split, using all retrieved human studies.

Only attributable statements in books dated before each cutoff contribute features. Undated
independent-use, relative-species and toxicity summaries are excluded from this temporal test.
The six-card interface display limit is disabled for measurement: every identified, on-subject
human study is considered, and pairs with an undated human study are excluded. No retrieved
pre-cutoff study does not prove a use was never tested. This is a retrospective snapshot analysis,
not a prospective prediction or proof of clinical benefit.
"""
import random
import re
from bisect import bisect_left, bisect_right
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, read_json, write_json, digest
from src.evidence import digest as digest_module
from src.evidence.digest import research_digest
from src.graph.store import GraphStore
from src.pipeline import Pipeline

CUTOFFS = (2005, 2010, 2015)
SEED = 20261103


def history_score(row, cutoff):
    """Only dated, attributable source statements; no future/undated auxiliary inputs."""
    statements = {}
    for statement in row.get('statements', []):
        dates = re.findall(r'\b(?:1[5-9]\d{2}|20\d{2})\b', statement.get('book', ''))
        if statement.get('eligible_for_priority') and dates and int(dates[-1]) < cutoff:
            statements[(statement['source_id'], statement['claim_id'])] = statement
    books = {s['book'] for s in statements.values()}
    return len(statements) + 2 * max(0, len(books) - 1)


def all_human_cards(pipeline, row):
    """Read the complete scientific cohort, never the UI's six-card excerpt."""
    taxon_id, condition_id = row['taxon_id'], row['condition_id']
    fake = {'resolutions':[{'candidates':[{'taxon_id':taxon_id,'name':row['taxon']}]}], 'conditions':[{'id':condition_id,'label':row['topic']}], 'historical_claims':[], 'evidence':[{'taxon_id':taxon_id,'condition_id':condition_id}]}
    previous = digest_module.DISPLAYED_STUDIES
    try:
        # This evaluator runs in its own process; restore the display setting
        # even on error. list[:None] selects every card without changing app code.
        digest_module.DISPLAYED_STUDIES = None
        digest = research_digest(fake, pipeline.taxmap, pipeline.topic_studies, pipeline.literature_size)
        return digest[0]['studies'] if digest else []
    finally:
        digest_module.DISPLAYED_STUDIES = previous


def year(value):
    text = str(value or '')[:4]
    return int(text) if text.isdigit() else None


def auc(scores, labels):
    positive = [s for s, y in zip(scores, labels) if y]
    negative = sorted(s for s, y in zip(scores, labels) if not y)
    if not positive or not negative:
        return None
    # Count the same positive/negative pair wins with sorted ranks. Ties still
    # count half; avoiding a quadratic loop makes the 5,000 shuffles practical.
    wins = sum(bisect_left(negative, p) + .5 * (bisect_right(negative, p) - bisect_left(negative, p)) for p in positive)
    return wins / (len(positive) * len(negative))


def banded_auc(scores, labels, bands):
    """Mean of per-band AUCs, weighted by the pairs each band can compare."""
    total, weight = 0.0, 0
    for band in set(bands):
        s = [x for x, b in zip(scores, bands) if b == band]
        y = [x for x, b in zip(labels, bands) if b == band]
        value = auc(s, y)
        if value is not None:
            pairs = sum(y) * (len(y) - sum(y))
            total, weight = total + value * pairs, weight + pairs
    return total / weight if weight else None


def interval(scores, labels, rounds=2000):
    rng, values = random.Random(SEED), []
    indices = list(range(len(scores)))
    for _ in range(rounds):
        draw = [rng.choice(indices) for _ in indices]
        value = auc([scores[i] for i in draw], [labels[i] for i in draw])
        if value is not None:
            values.append(value)
    values.sort()
    return [round(values[int(0.025 * len(values))], 3), round(values[int(0.975 * len(values)) - 1], 3)] if values else None


def permutation_p(scores, labels, bands, observed, rounds=5000):
    """Labels shuffled within bands, so popularity alone cannot produce the agreement."""
    rng, hits = random.Random(SEED), 0
    groups = {}
    for index, band in enumerate(bands):
        groups.setdefault(band, []).append(index)
    for _ in range(rounds):
        shuffled = list(labels)
        for members in groups.values():
            values = [labels[i] for i in members]
            rng.shuffle(values)
            for i, v in zip(members, values):
                shuffled[i] = v
        value = banded_auc(scores, shuffled, bands)
        hits += value is not None and value >= observed
    return round((hits + 1) / (rounds + 1), 4)


# First run, 2026-11-02, with the design fixed beforehand; later runs follow fixes to the map.
FIRST_RUN = {"created_at": "2026-11-02T16:41:58.863956+00:00", "pairs_in_map": 1611, "cutoffs": {"2005": {"eligible_pairs": 1571, "tested_in_humans_after": {"pairs_with_outcome": 202, "auc_history_score": 0.643, "auc_95_interval": [0.598, 0.688], "auc_prior_publications_only": 0.635, "auc_history_within_publication_bands": 0.611, "permutation_p_within_bands": 0.0002, "top_decile_rate": 0.248, "overall_rate": 0.129}, "benefit_reported_after": {"pairs_with_outcome": 152, "auc_history_score": 0.665, "auc_95_interval": [0.616, 0.714], "auc_prior_publications_only": 0.64, "auc_history_within_publication_bands": 0.645, "permutation_p_within_bands": 0.0002, "top_decile_rate": 0.204, "overall_rate": 0.097}}, "2010": {"eligible_pairs": 1542, "tested_in_humans_after": {"pairs_with_outcome": 173, "auc_history_score": 0.638, "auc_95_interval": [0.594, 0.686], "auc_prior_publications_only": 0.675, "auc_history_within_publication_bands": 0.586, "permutation_p_within_bands": 0.0004, "top_decile_rate": 0.227, "overall_rate": 0.112}, "benefit_reported_after": {"pairs_with_outcome": 130, "auc_history_score": 0.659, "auc_95_interval": [0.612, 0.709], "auc_prior_publications_only": 0.678, "auc_history_within_publication_bands": 0.614, "permutation_p_within_bands": 0.0002, "top_decile_rate": 0.188, "overall_rate": 0.084}}, "2015": {"eligible_pairs": 1507, "tested_in_humans_after": {"pairs_with_outcome": 138, "auc_history_score": 0.634, "auc_95_interval": [0.583, 0.682], "auc_prior_publications_only": 0.694, "auc_history_within_publication_bands": 0.581, "permutation_p_within_bands": 0.0018, "top_decile_rate": 0.187, "overall_rate": 0.092}, "benefit_reported_after": {"pairs_with_outcome": 102, "auc_history_score": 0.649, "auc_95_interval": [0.591, 0.705], "auc_prior_publications_only": 0.678, "auc_history_within_publication_bands": 0.605, "permutation_p_within_bands": 0.0006, "top_decile_rate": 0.16, "overall_rate": 0.068}}}}

def main():
    evidence_map = read_json(ROOT / 'reports/evidence_map.json')['rows']
    pairs = []
    with tempfile.TemporaryDirectory(prefix='foliatrace-foresight-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'f.sqlite'))
        for row in evidence_map:
            taxon_id, condition_id = row['taxon_id'], row['condition_id']
            if taxon_id not in p.taxmap:
                continue
            cards = all_human_cards(p, row)
            topic_rows = p.topic_studies(taxon_id, condition_id)
            published = [year(r['paper'].get('year')) for r in topic_rows]
            human = {c['paper_id']:(year(c.get('year')),c.get('direction')) for c in cards}
            pairs.append({'taxon_id':taxon_id, 'condition_id':condition_id, 'taxon': row['taxon'], 'topic': row['topic'], 'scores': {cutoff:history_score(row,cutoff) for cutoff in CUTOFFS}, 'human':list(human.values()), 'human_records':[{'paper_id':paper_id,'year':values[0],'direction':values[1]} for paper_id,values in human.items()], 'publications':[{'paper_id':r['paper']['id'],'year':year(r['paper'].get('year'))} for r in topic_rows], 'published': [y for y in published if y]})
    report = {'created_at': now(), 'code_fingerprint': p.code_fingerprint, 'snapshot_sha256':p.snapshot, 'evaluator_sha256':digest(Path(__file__).read_bytes()), 'evidence_map_sha256':digest((ROOT/'reports/evidence_map.json').read_bytes()), 'scope': __doc__.strip().split('\n\n')[0], 'pairs_in_map': len(pairs), 'cutoffs': {}}
    for cutoff in CUTOFFS:
        eligible = [r for r in pairs if r['scores'][cutoff] > 0 and not any(y is None or y < cutoff for y, _ in r['human'])]
        scores = [r['scores'][cutoff] for r in eligible]
        tested = [any(y and y >= cutoff for y, _ in r['human']) for r in eligible]
        favourable = [any(y and y >= cutoff and d == 'SUPPORTS' for y, d in r['human']) for r in eligible]
        before = [sum(y < cutoff for y in r['published']) for r in eligible]
        ranked = sorted(set(before))
        median = ranked[len(ranked) // 2] if ranked else 0
        bands = [0 if b == 0 else 1 if b <= median else 2 for b in before]
        result = {'eligible_pairs': len(eligible), 'pairs_without_dated_source_support':sum(r['scores'][cutoff] == 0 for r in pairs), 'pairs_with_undated_human_study_excluded':sum(any(y is None for y,_ in r['human']) for r in pairs)}
        for label, outcome in (('tested_in_humans_after', tested), ('benefit_reported_after', favourable)):
            observed = banded_auc(scores, outcome, bands)
            # The map itself is ordered partly by modern research state. A stable
            # sort by history score alone would inherit that order for ties.
            # Taxon/topic spelling settles ties independently of modern outcomes.
            top = sorted(range(len(eligible)), key=lambda i: (-scores[i], eligible[i]['taxon'], eligible[i]['topic']))[:max(1, len(eligible) // 10)]
            rounded = lambda value:round(value,3) if value is not None else None
            result[label] = {'pairs_with_outcome': sum(outcome), 'auc_history_score': rounded(auc(scores, outcome)), 'auc_95_interval': interval(scores, outcome), 'auc_prior_publications_only': rounded(auc(before, outcome)), 'auc_history_within_publication_bands': rounded(observed), 'permutation_p_within_bands': permutation_p(scores, outcome, bands, observed) if observed is not None else None, 'top_decile_rate': round(sum(outcome[i] for i in top) / len(top), 3) if top else None, 'overall_rate': round(sum(outcome) / len(outcome), 3) if outcome else None}
        report['cutoffs'][str(cutoff)] = result
        print(cutoff, result, flush=True)
    # The run made before any change to the map stays beside every later figure.
    report['first_run'] = FIRST_RUN
    report['protocol_version'] = 'SOURCE_ONLY_ALL_HUMAN_STUDIES_V2'
    report['historical_feature_policy'] = 'Count unique eligible source statements and two points per additional book, only when the printed source year precedes the cutoff. No Duke places, related-species counts, current research states or undated toxicity inputs.'
    report['human_study_selection'] = 'Every identified, on-subject human study in the retrieved snapshot, deduplicated by paper ID; no interface display cap. Undated-human pairs excluded.'
    report['first_run_validity'] = {'status':'SUPERSEDED_EXPLORATORY_NOT_VALIDATED_ASOF_FORECAST','reasons':['Used the six-card UI excerpt for temporal eligibility and outcomes; older human studies could be omitted.','Used independent-use and relative-species summaries without publication-date filtering.'],'original_numbers_preserved':True}
    report['top_decile_tiebreak'] = 'History score descending, then taxon and topic spelling. No inherited modern-research map order.'
    manifest_path = ROOT/'reports/temporal_cohort_manifest.json'
    write_json(manifest_path,{'created_at':report['created_at'],'code_fingerprint':p.code_fingerprint,'snapshot_sha256':p.snapshot,'evaluator_sha256':report['evaluator_sha256'],'evidence_map_sha256':report['evidence_map_sha256'],'scope':'Recomputable pair-level temporal cohort. IDs, dates and automated directions only; no abstract prose. Every retrieved human card is retained before eligibility screening.','pairs':pairs})
    report['cohort_manifest']={'file':'reports/temporal_cohort_manifest.json','sha256':digest(manifest_path.read_bytes()),'pairs':len(pairs)}
    write_json(ROOT / 'reports/lead_foresight.json', report)


if __name__ == '__main__':
    main()
