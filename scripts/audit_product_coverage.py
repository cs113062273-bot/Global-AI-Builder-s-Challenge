"""Measure usable snapshot coverage and source-span integrity; no accuracy inflation."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, write_json, now, read_json
from src.pipeline import Pipeline
from src.nlp.extract import normalize


def main():
    p = Pipeline()
    coverage = []
    scientific_aliases = [(t['id'], normalize(a['name'])) for t in p.taxa for a in t['aliases'] if a['kind'] != 'VERNACULAR']
    for s in p.passages + p.extra_passages:
        text = s['title'] + '\n\n' + s['text']
        extracted = p.extractor.extract(text, section_subject=True)
        headings = [m for m in extracted['mentions'] if m['end'] <= len(s['title'])]
        candidates = {c['taxon_id'] for m in headings for c in p.resolver.resolve(m['text'], method='exact')['candidates']}
        normalized_body = ' ' + normalize(s['text']) + ' '
        scientific = {id for id, name in scientific_aliases if ' ' + name + ' ' in normalized_body}
        coverage.append({'source_id': s['id'], 'heading': s['title'], 'heading_candidates': sorted(candidates), 'scientific_taxa_mentioned': sorted(scientific)})
    corpus = read_json(ROOT / 'reports/corpus_mining.json')
    assert corpus['code_fingerprint'] == p.code_fingerprint and corpus['snapshot_sha256'] == p.snapshot
    texts = {s['id']: s['title'] + '\n\n' + s['text'] for s in p.passages + p.extra_passages}
    fields = 0
    for r in corpus['records']:
        text, span = texts[r['source_id']], r['statement']
        assert text[span['start']:span['end']] == span['text']
        for span in r['names'] + r['conditions'] + r['parts'] + r['preparations'] + r['routes'] + r.get('dosage_expressions', []):
            assert text[span['start']:span['end']] == span.get('text', span.get('original'))
            fields += 1
    report = {'created_at': now(), 'snapshot_sha256': p.snapshot, 'code_fingerprint': p.code_fingerprint, 'taxa': len(p.taxa), 'original_taxa': p.base_taxa_count, 'papers': len(p.papers), 'chapters': len(coverage), 'statement_records': len(corpus['records']), 'statement_roles': dict(Counter(r['statement_role'] for r in corpus['records'])), 'verified_field_spans': fields, 'all_source_and_field_spans_exact': True, 'sources_with_heading_candidate': sum(bool(r['heading_candidates']) for r in coverage), 'sources_with_scientific_name_in_snapshot': sum(bool(r['scientific_taxa_mentioned']) for r in coverage), 'coverage': coverage, 'scope': 'Snapshot and lexical coverage, not identity correctness or extraction precision. Includes historical adverse effects and background separately from therapeutic uses. Frozen original 24-taxon heading-only benchmark stays separate from expanded-source ingestion.'}
    write_json(ROOT / 'reports/product_coverage.json', report)
    print({k: v for k,v in report.items() if k not in ('coverage', 'scope')})


if __name__ == '__main__':
    main()
