"""Reproduce the frozen public-corpus seed-recovery comparison. Never overwrite a run."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, digest, read_json, write_json, now
from src.retrieval.index import LiteratureIndex
from src.evidence.question_search import compare_question


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Choose a fresh report path; prior results are preserved')
    path = ROOT / 'benchmark/fixtures/question_search_2026-11-13.json'
    checksum = path.with_suffix('.sha256').read_text(encoding='utf-8').strip()
    if digest(path.read_bytes()) != checksum:
        raise ValueError('Frozen task controls differ from their checksum')
    fixtures = read_json(path)
    paths = [ROOT / 'data/demo/papers.json', ROOT / 'data/demo/papers_extended.json']
    papers = read_json(paths[0]) + read_json(paths[1])['papers']
    papers = list({p['id']: p for p in papers}.values())
    taxa = read_json(ROOT / 'data/demo/taxa.json')
    more = read_json(ROOT / 'data/demo/taxa_core.json')['taxa']
    taxa = list({t['name']: t for t in more + taxa}.values())
    index = LiteratureIndex(papers, taxa)
    rows = []
    report = {'created_at': now(), 'protocol': fixtures, 'fixtures_sha256': checksum,
              'corpus_files_sha256': {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in paths},
              'implementation_sha256': digest((ROOT / 'src/evidence/question_search.py').read_bytes()),
              'scope': '12 AI-authored development task controls; source-seed rank only, not expert gold, full relevance, clinical quality, commercial head-to-head, or independent blind testing. Common-name-only ranks are reported separately and never counted as species-confirmed retrieval.',
              'rows': rows}
    write_json(args.output, report)
    for case in fixtures['cases']:
        t = next(t for t in taxa if t['name'] == case['taxon'])
        comparison = compare_question(index, [t], case['question'])
        b = comparison['branches'][0]
        def rank(ids):
            return ids.index(case['seed']) + 1 if case['seed'] in ids else None
        u = b.get('unconfirmed_name_leads', {})
        rows.append({'case': case, 'keyword_seed_rank': rank(b['pool_ids']),
                     'unconfirmed_keyword_seed_rank': rank(u.get('pool_ids', [])),
                     'unconfirmed_ai_seed_rank': rank(u.get('ai_ranked_ids', [])),
                     'ai_seed_rank': rank(b['ai_ranked_ids']), 'comparison': comparison})
        write_json(args.output, report)
        print(case['id'], 'keyword', rows[-1]['keyword_seed_rank'], 'AI', rows[-1]['ai_seed_rank'], flush=True)
    report['metrics'] = {method: {
        'seed_hit_at_3': sum(0 < (r[method+'_seed_rank'] or 999) <= 3 for r in rows) / len(rows),
        'seed_mrr': sum(1 / r[method+'_seed_rank'] if r[method+'_seed_rank'] else 0 for r in rows) / len(rows),
        'seeds_present': sum(r[method+'_seed_rank'] is not None for r in rows)
    } for method in ('keyword', 'ai')}
    report['unconfirmed_name_seed_ranks'] = [{'id': r['case']['id'],
        'keyword': r['unconfirmed_keyword_seed_rank'], 'ai': r['unconfirmed_ai_seed_rank']}
        for r in rows if r['keyword_seed_rank'] is None]
    write_json(args.output, report)
    print(json.dumps(report['metrics']), flush=True)


if __name__ == '__main__':
    main()
