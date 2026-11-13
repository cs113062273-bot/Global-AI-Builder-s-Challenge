"""Does the reading agree with Europe's herbal regulators, with no annotation by this project?

Each plant and topic in an EU herbal monograph is a question. The committee files it as
well-established use, which needs clinical evidence, or traditional use, which rests on long use.
The labels are the committee's and were read from the monographs by rule. Monographs on the same
substance are hidden from nothing, because the digest reads PubMed and never the monograph.

Reported: how often the reading calls each class favourable, and the chance that a random
well-established pair outranks a random traditional pair (AUC, ties counted half).
"""
import random
import sys
import tempfile
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, write_json
from src.evidence.digest import topic_digest
from src.evidence.regulatory import regulatory
from src.graph.store import GraphStore
from src.pipeline import Pipeline
from src.taxonomy.open_world import reconcile_scientific

RANK = {'HUMAN_FINDINGS_FAVOURABLE': 3, 'HUMAN_FINDINGS_EARLY': 2, 'HUMAN_FINDINGS_MIXED': 2, 'HUMAN_STUDIED_RESULT_UNCLEAR': 1, 'HUMAN_NO_BENEFIT_REPORTED': 0}
ROUNDS, SEED = 2000, 20261103
FIRST_BLIND_RUN = {'pairs': 163, 'well_established': 15, 'traditional': 148, 'auc': 0.599, 'auc_95_interval': [0.464, 0.736], 'well_established_human_study_found': 0.6, 'traditional_human_study_found': 0.378, 'note': 'Before the topic reading was corrected and drug names were added.'}


def auc(positive, negative):
    wins = sum((a > b) + 0.5 * (a == b) for a in positive for b in negative)
    return wins / max(len(positive) * len(negative), 1)


def main():
    panel = regulatory()
    questions = sorted((taxon_id, topic, row['class'], row['substance']) for taxon_id, topics in panel.by_taxon.items() for topic, row in topics.items())
    rows = []
    with tempfile.TemporaryDirectory(prefix='foliatrace-ema-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        names = {}
        for taxon_id, topic, label, substance in questions:
            taxon = p.taxmap.get(taxon_id)
            if not taxon:
                name = names.get(taxon_id) or next((s['name'] for plant in panel_plants() for s in plant.get('species', []) if s['id'] == taxon_id), None)
                found = reconcile_scientific(p.client, name) if name else None
                taxon = p.register_taxon(found) if found else None
            if not taxon:
                rows.append({'taxon': taxon_id, 'topic': topic, 'class': label, 'state': 'NOT_READ', 'score': 0})
                continue
            condition = f'condition:{topic}'
            p.ensure_literature([taxon['id']], {taxon['id']: {condition}})
            digest = topic_digest(p, taxon, condition) if p.topic_studies(taxon['id'], condition) else None
            state = digest['state'] if digest else 'NO_STUDY_RETRIEVED'
            rows.append({'taxon': taxon['name'], 'topic': topic, 'class': label, 'substance': substance, 'state': state, 'human_studies': digest['human_studies'] if digest else 0, 'score': RANK.get(state, 0)})
            print(taxon['name'], topic, label[:4], state, flush=True)
    good = [r['score'] for r in rows if r['class'] == 'WELL_ESTABLISHED']
    long_use = [r['score'] for r in rows if r['class'] == 'TRADITIONAL']
    rng = random.Random(SEED)
    resampled = sorted(auc(rng.choices(good, k=len(good)), rng.choices(long_use, k=len(long_use))) for _ in range(ROUNDS))
    summary = {'created_at': now(), 'tier': 'EUROPEAN_REGULATOR_COMMITTEE_READ_BY_RULE', 'scope': 'Well-established use needs clinical evidence; traditional use does not exclude benefit. Labels were read from EU herbal monographs by rule, and no project annotator touched them.', 'pairs': len(rows), 'well_established': len(good), 'traditional': len(long_use), 'auc': round(auc(good, long_use), 3), 'auc_95_interval': [round(resampled[int(.025 * ROUNDS)], 3), round(resampled[int(.975 * ROUNDS)], 3)]}
    for name, label in (('well_established', 'WELL_ESTABLISHED'), ('traditional', 'TRADITIONAL')):
        group = [r for r in rows if r['class'] == label]
        states = Counter(r['state'] for r in group)
        summary[f'{name}_read_as_favourable'] = round(states['HUMAN_FINDINGS_FAVOURABLE'] / max(len(group), 1), 3)
        summary[f'{name}_human_study_found'] = round(sum(r.get('human_studies', 0) > 0 for r in group) / max(len(group), 1), 3)
        summary[f'{name}_states'] = dict(states)
    # The one blind run stays beside any later figure.
    summary['first_blind_run'] = FIRST_BLIND_RUN
    summary['code_fingerprint'] = p.code_fingerprint
    write_json(ROOT / 'reports/regulator_agreement.json', {**summary, 'rows': rows})
    print({k: v for k, v in summary.items() if 'states' not in k})


def panel_plants():
    from src.common import read_json
    from src.evidence.regulatory import PATH
    return read_json(PATH)['plants']


if __name__ == '__main__':
    main()
