"""Whole-product measurement. Every figure in the docs and the Methods view comes from this run."""
import collections
import json
import re
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, read_json, write_json
from src.pipeline import Pipeline
from src.graph.store import GraphStore
from src.nlp.extract import normalize
from src.nlp.headings import heading_names

SOURCE = {'id': 'user-provided', 'title': 'evaluation', 'licence': 'USER_RIGHTS_UNVERIFIED', 'url': None, 'context': '', 'community': None}
HUMAN = {'CLINICAL_TRIAL', 'META_ANALYSIS', 'SYSTEMATIC_REVIEW', 'OBSERVATIONAL_HUMAN'}
PARENTHETICAL = re.compile(r'\(\s*[A-Z][a-z]+(?:\s+[a-z-]+)?\s*\)')


def source_of(passage):
    return {k: v for k, v in passage.items() if k != 'text'}


def coverage(p):
    heads, chapters = collections.Counter(), collections.Counter()
    reach, relations, states, roles, scope, multi = set(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), []
    false_names = collections.Counter()
    latency = []
    for passage in p.passages + p.extra_passages:
        text = passage['title'] + '\n\n' + passage['text']
        result = p.analyze(text, source=source_of(passage), method='bm25', persist=False)
        latency.append(result['performance']['latency_ms'])
        chapters['total'] += 1
        chapters['with_evidence'] += bool(result['evidence'])
        mentions = {m['id']: m for m in result['mentions']}
        subject = [r for r in result['resolutions'] if mentions[r['mention_id']]['method'] == 'SOURCE_HEADING_SUBJECT']
        for resolution in subject:
            heads[resolution['status']] += 1
        chapters['subject_resolved'] += any(r['candidates'] for r in subject)
        ids = {c['taxon_id'] for r in subject for c in r['candidates']}
        rows = [e for e in result['evidence'] if e['taxon_id'] in ids]
        chapters['subject_has_papers'] += bool(rows)
        leading = {c['taxon_id'] for r in subject for c in r['candidates'][:1]}
        chapters['subject_has_human_study'] += any(d['taxon_id'] in ids and d['human_studies'] for d in result['research_digest'])
        chapters['leading_plant_has_human_study'] += any(d['taxon_id'] in leading and d['human_studies'] for d in result['research_digest'])
        chapters['leading_plant_has_stated_human_result'] += any(d['taxon_id'] in leading and d['state'] in ('HUMAN_FINDINGS_FAVOURABLE', 'HUMAN_FINDINGS_EARLY', 'HUMAN_FINDINGS_MIXED', 'HUMAN_NO_BENEFIT_REPORTED') for d in result['research_digest'])
        for e in result['evidence']:
            reach.add(e['paper']['id'])
            relations[e['relation']['relation']] += 1
        for row in result['research_digest']:
            states[row['state']] += 1
        for claim in result['historical_claims']:
            roles[claim['statement_role']] += 1
            scope[claim['relation_scope']] += 1
        for group in result['identity_counterfactuals']:
            with_papers = sum(bool(b['papers']) for b in group['branches'])
            if len(group['branches']) > 1:
                multi.append({'name': group['label'], 'chapter': passage['title'], 'branches': len(group['branches']), 'with_papers': with_papers, 'differing_pairs': sum(bool(x['only_a'] or x['only_b']) for x in group['pairs'])})
        for mention in result['mentions']:
            if mention['normalized'] in ('drop', 'drops'):
                false_names[mention['normalized']] += 1
    uses = roles['THERAPEUTIC_USE_RECORDED']
    return {'chapters': dict(chapters), 'heading_status': dict(heads), 'papers_in_snapshot': len(p.papers), 'papers_reachable_from_chapters': len(reach), 'relations': dict(relations), 'research_states': dict(states), 'statement_roles': dict(roles), 'statement_scopes': dict(scope), 'use_statements': uses, 'names_with_several_candidates': len(multi), 'names_with_two_branches_with_papers': sum(m['with_papers'] >= 2 for m in multi), 'names_where_candidates_reach_different_papers': sum(m['differing_pairs'] > 0 for m in multi), 'false_name_hits': dict(false_names), 'latency_ms_median': sorted(latency)[len(latency) // 2], 'latency_ms_max': max(latency)}


def transfer(p, label):
    """Frozen Fernie set: hide the author's Latin names, then recover them from the heading."""
    reference = read_json(ROOT / 'benchmark/historical_transfer/fernie_reference.json')
    audit = read_json(ROOT / 'benchmark/historical_transfer/fernie_ai_audit.json')['verdicts']
    by_anchor = {passage['url'].rsplit('#', 1)[-1]: passage for passage in p.extra_passages}
    by_name = {t['name']: t for t in p.taxa}
    outcome = collections.Counter()
    rows = []
    for record in reference['records']:
        if audit.get(record['id'], {}).get('verdict', 'SUBJECT') != 'SUBJECT':
            continue
        passage = by_anchor.get(record['anchor'])
        if not passage:
            outcome['no_passage'] += 1
            continue
        masked = passage['text'].replace(record['author_name'], ' ' * len(record['author_name']))
        masked = PARENTHETICAL.sub(lambda m: ' ' * len(m.group()), masked)
        result = p.analyze(passage['title'] + '\n\n' + masked, source=source_of(passage), method='bm25', persist=False)
        mentions = {m['id']: m for m in result['mentions']}
        candidates = []
        for resolution in result['resolutions']:
            if mentions[resolution['mention_id']]['method'] == 'SOURCE_HEADING_SUBJECT':
                candidates += [c['name'] for c in resolution['candidates']]
        wanted = record['reference_name']
        author = record['author_name']

        def hit(name):
            """The reference, or a GBIF synonym of it: both name the same accepted species."""
            taxon = by_name.get(name, {})
            names = {a['name'] for a in taxon.get('aliases', []) if a['kind'] in ('ACCEPTED_NAME', 'SYNONYM', 'INPUT_SYNONYM_MATCH')} | {name}
            if record['reference_rank'] == 'SPECIES':
                return wanted in names or author in names
            genera = {n.split()[0] for n in names}
            return record['reference_genus'] in genera or author.split()[0] in genera
        first = bool(candidates) and hit(candidates[0])
        same_genus = bool(candidates) and candidates[0].split()[0] in {wanted.split()[0], author.split()[0]}
        outcome['genus_first'] += first or same_genus
        anywhere = any(hit(name) for name in candidates)
        outcome['correct_first' if first else 'correct_listed' if anywhere else 'wrong' if candidates else 'no_answer'] += 1
        rows.append({'id': record['id'], 'query': record['query'], 'reference': wanted, 'candidates': candidates[:5]})
    total = sum(v for k, v in outcome.items() if k not in ('no_passage', 'genus_first'))
    answered = total - outcome['no_answer']
    return {'label': label, 'records': total, **dict(outcome), 'genus_top1_of_all': round(outcome['genus_first'] / max(total, 1), 3), 'top1_of_all': round(outcome['correct_first'] / max(total, 1), 3), 'top1_of_answered': round(outcome['correct_first'] / max(answered, 1), 3), 'listed_of_all': round((outcome['correct_first'] + outcome['correct_listed']) / max(total, 1), 3), 'rows': rows}


def external(p, filename='external_texts.json'):
    panel = read_json(ROOT / 'benchmark/gold' / filename)
    rows = []
    for item in panel['passages']:
        result = p.analyze(item['text'], source={**SOURCE, 'title': item['id']}, method='bm25', persist=False)
        found = {c['name'] for r in result['resolutions'] for c in r['candidates']}
        expected = set(item['plants'])
        hit = {name for name in expected if name in found or any(f.split()[0] == name.split()[0] for f in found)}
        rows.append({'id': item['id'], 'kind': item['kind'], 'language': result['language'], 'expected': len(expected), 'found': len(hit), 'missed': sorted(expected - hit), 'unexpected': sorted(f for f in found if not any(f.split()[0] == n.split()[0] for n in expected))[:6], 'statements': len(result['historical_claims']), 'publications': len({e['paper']['id'] for e in result['evidence']}), 'on_demand': len(result['literature_access']['plants_read_on_demand'])})
    expected, found = sum(r['expected'] for r in rows), sum(r['found'] for r in rows)
    return {'tier': panel['tier'], 'passages': len(rows), 'plants_expected': expected, 'plants_found': found, 'recall': round(found / expected, 3), 'passages_with_statements': sum(r['statements'] > 0 for r in rows), 'passages_with_publications': sum(r['publications'] > 0 for r in rows), 'rows': rows}


def audit():
    row = read_json(ROOT / 'benchmark/gold/statement_audit.json')
    return {'tier': row['tier'], 'n': row['n'], 'seed': row['seed'], 'use_precision': row['precision'], 'use_recall': row['recall_estimated'], 'topic_correct': row['topic_correct'], 'plant_name_correct': row['plant_name_correct'], 'note': row['note']}


def main():
    with tempfile.TemporaryDirectory(prefix='foliatrace-eval-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        no_lexicon = Pipeline(store=GraphStore(Path(tmp) / 'b.sqlite'), use_lexicon=False)
        report = {'created_at': now(), 'snapshot_sha256': p.snapshot, 'code_fingerprint': p.code_fingerprint, 'scope': 'Self-measured on this repository. Transfer references are author-asserted, and the external panel is AI-written; neither is expert gold.', 'coverage': coverage(p), 'identity_transfer': {'baseline_gbif_vernacular': {'correct': 24, 'wrong': 21, 'no_answer': 10, 'top1_of_all': .436, 'top1_of_answered': .533}, 'with_historical_lexicon': transfer(p, 'with lexicon'), 'without_historical_lexicon': transfer(no_lexicon, 'without lexicon')}}
        report['external_texts'] = external(p)
        report['external_texts_final'] = external(p, 'external_texts_final.json')
        report['statement_audit'] = audit()
    write_json(ROOT / 'reports/product_evaluation.json', report)
    print(json.dumps({k: v for k, v in report['coverage'].items()}, ensure_ascii=False))
    print({k: {x: y for x, y in v.items() if x != 'rows'} for k, v in report['identity_transfer'].items()})
    for key in ('external_texts', 'external_texts_final'):
        print(key, {k: v for k, v in report[key].items() if k != 'rows'})
        for row in report[key]['rows']:
            print(row)


if __name__ == '__main__':
    main()
