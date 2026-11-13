"""Aggregate every chapter into one plant-by-topic map of history against modern research."""
import sys
import tempfile
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, write_json, now
from src.evidence.digest import outside_knowledge
from src.evidence.map_support import statement_subjects, priority
from src.pipeline import Pipeline
from src.nlp.assertions import eligible_conditions
from src.graph.store import GraphStore
from src.evidence.integrity import publication_status

def main():
    with tempfile.TemporaryDirectory(prefix='foliatrace-map-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'map.sqlite'))
        merged = {}
        for passage in p.passages + p.extra_passages:
            if {passage['id'], passage.get('source_id')} & p.withdrawn():
                continue
            text = passage['title'] + '\n\n' + passage['text']
            result = p.analyze(text, source={k: v for k, v in passage.items() if k != 'text'}, method='bm25', persist=False)
            book = passage.get('collection') or 'Culpeper 1850'
            mentions = {m['id']: m for m in result['mentions']}
            leading = {}
            for resolution in result['resolutions']:
                if mentions.get(resolution['mention_id'], {}).get('method') == 'SOURCE_HEADING_SUBJECT' and resolution['candidates']:
                    leading[resolution['candidates'][0]['taxon_id']] = resolution['candidates'][0]['name']
            digest = {(r['taxon_id'], r['condition_id']): r for r in result['research_digest']}
            for claim in result['historical_claims']:
                if claim['statement_role'] != 'THERAPEUTIC_USE_RECORDED' or claim.get('negated') or claim.get('practice') in ('RITUAL_OR_AMULET', 'NON_PLANT_REMEDY'):
                    continue
                linked_subjects = statement_subjects(claim, result)
                for condition_id in {c['id'] for c in eligible_conditions(claim)}:
                    label = next(c['label'] for c in claim['conditions'] if c['id'] == condition_id)
                    for taxon_id, support in linked_subjects.items():
                        name = leading[taxon_id]
                        row = merged.setdefault((taxon_id, condition_id), {'taxon_id': taxon_id, 'taxon': name, 'condition_id': condition_id, 'topic': label, 'historical_statements': 0, 'direct_statements': 0, 'uncertain_statements': 0, 'priority_books': set(), 'books': set(), 'headings': set(), 'passages': {}, 'statements': [], 'preparations': set(), 'digest': None})
                        row['historical_statements'] += 1
                        row['direct_statements' if support['eligible_for_priority'] else 'uncertain_statements'] += 1
                        if support['eligible_for_priority']:
                            row['priority_books'].add(book)
                        row['books'].add(book)
                        row['headings'].add(passage['title'].strip(' .'))
                        row['passages'][passage['id']] = {'id': passage['id'], 'title': passage['title']}
                        row['statements'].append({'book': book, 'heading': passage['title'].strip(' .'), 'text': claim['support']['text'], 'statement': claim['support'], 'source_id': passage['id'], 'claim_id': claim['id'], 'source_url': passage['url'], 'licence': passage['licence'], 'relation_scope': claim['relation_scope'], **support})
                        if support['eligible_for_priority']:
                            row['preparations'].update(p['text'].casefold() for p in claim.get('preparation', []))
                        found = digest.get((taxon_id, condition_id))
                        if found and (row['digest'] is None or found['publications'] > row['digest']['publications']):
                            row['digest'] = found
        rows = []
        for row in merged.values():
            found = row.pop('digest') or {}
            state = found.get('state', 'NO_STUDY_RETRIEVED')
            books = sorted(row.pop('books'))
            headings = sorted(row.pop('headings'))
            passages = list(row.pop('passages').values())
            row['preparations'] = sorted(row['preparations'])[:4]
            outside = outside_knowledge({'id': row['taxon_id'], 'name': row['taxon']}, row['condition_id'])
            lead, components = priority(row, state, outside)
            row['priority_books'] = sorted(row['priority_books'])
            row['quotes'] = sorted(row['statements'], key=lambda s: not s['eligible_for_priority'])[:2]
            rows.append({**row, **outside, 'priority_components': components, 'books': books, 'headings': headings, 'passages': passages, 'state': state, 'human_studies': found.get('human_studies', 0), 'isolated_plant_studies': found.get('isolated_plant_studies', 0), 'assessment_basis': found.get('assessment_basis'), 'syntheses': found.get('syntheses', 0), 'preclinical_studies': found.get('preclinical_studies', 0), 'favourable': found.get('favourable', 0), 'no_benefit': found.get('no_benefit', 0), 'mixed': found.get('mixed', 0), 'publications': found.get('publications', 0), 'best_study': found.get('best_study'), 'studies': found.get('studies', []), 'combination_only': found.get('combination_only', False), 'lead_score': lead})
        rows.sort(key=lambda r: (-r['lead_score'], -r['historical_statements'], r['taxon'], r['condition_id']))
        counts = Counter(r['state'] for r in rows)
        write_json(ROOT / 'reports/evidence_map.json', {'created_at': now(), 'schema_version': 2, 'publication_policy_sha256': publication_status(p.index.papers, p.withdrawn())['policy_sha256'], 'snapshot_sha256': p.snapshot, 'code_fingerprint': p.code_fingerprint, 'figure_type': 'DEVELOPMENT_RERUN', 'rows': rows, 'counts': dict(counts), 'totals': {'pairs': len(rows), 'plants': len({r['taxon_id'] for r in rows}), 'with_human_studies': sum(r['human_studies'] > 0 for r in rows), 'leads': sum(r['lead_score'] >= 6 for r in rows)}, 'scope': 'Primary candidate assumptions for chapter plants, linked through each exact source statement. Uncertain and multi-plant historical links remain visible but add no lead-priority weight. Directions report species/topic research; priority is not efficacy.'})
        print(len(rows), dict(counts), flush=True)


if __name__ == '__main__':
    main()
