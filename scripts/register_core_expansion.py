"""Append scoped attribution for new data without rewriting prior release decisions."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, now


def main():
    registry = read_json(ROOT / 'data/source_registry.yaml')
    sources = {s['source_id']: s for s in registry['sources']}
    sources['chembl']['licence'] = 'CC-BY-SA-3.0'
    sources['chembl']['redistribution_allowed'] = 'YES'
    sources['chembl']['retrieval_date'] = now()[:10]
    sources['chembl']['data_categories_used'] = ['35 selected assay measurements; five exact InChIKey mappings; target identifiers']
    sources['chembl']['status'] = 'APPROVED'
    sources['chembl']['notes'] = 'Selected ChEMBL_37 derived data retains CC BY-SA 3.0 separately from MIT code. No plant-constituent assertion or clinical efficacy claim. Six requested compounds; hypericin had no unique exact-structure mapping and was not guessed.'
    sources['chembl']['cache_policy'] = 'Attributed selected snapshot; API response cache private/ignored; derived data stays CC BY-SA 3.0'
    releases = read_json(ROOT / 'data/releases.json')
    existing = {r['id']: r for r in releases['releases']}
    existing['fernie-19352-full-chapters'] = {'id': 'fernie-19352-full-chapters', 'source_id': 'fernie', 'title': 'Herbal Simples, William Thomas Fernie, second edition (1897), 143 chapter prose selections', 'licence': 'PUBLIC_DOMAIN_HISTORICAL_TEXT', 'url': 'https://www.gutenberg.org/ebooks/19352', 'retrieved_at': read_json(ROOT / 'data/second_corpus.lock.json')['source_provenance']['retrieved_at'], 'allowed_fields': ['historical paragraph prose'], 'scope': 'Historical text only, no images or modern notes; original section context retained. Gutenberg public-domain status is US; applicable local law still applies.'}
    existing['chembl37-selected-assays'] = {'id': 'chembl37-selected-assays', 'source_id': 'chembl', 'title': 'ChEMBL_37 selected exact-structure assay records', 'licence': 'CC-BY-SA-3.0', 'url': 'https://chembl.gitbook.io/chembl-interface-documentation/about', 'retrieved_at': now(), 'allowed_fields': ['selected assay measurements', 'target metadata', 'exact structure keys', 'document identifiers'], 'scope': 'Modified subset in data/demo/mechanisms.json and associated exported assay fields is licensed CC BY-SA 3.0; retain EMBL-EBI/ChEMBL attribution and original document references. MIT code does not relicense this data.'}
    corpus = ROOT / 'benchmark/direction_corpus'
    papers = {r['paper']['id']: r['paper'] for split in ('train', 'validation', 'test') for r in read_json(corpus / (split + '.json'))}
    for p in papers.values():
        id = 'direction-corpus-' + p['id']
        existing[id] = {'id': id, 'source_id': 'evidence_inference_annotations', 'title': p['title'], 'authors': p['authors'], 'licence': p['licence'], 'url': p['url'], 'retrieved_at': p['provenance']['retrieved_at'], 'rights_evidence': p['provenance']['url'], 'allowed_fields': ['published outcome annotations', 'selected original-article evidence spans'], 'scope': 'Original article CC BY/CC0 per Europe PMC; Evidence Inference annotation repository MIT. No full article or figures redistributed.'}
    if 'fernie' not in sources:
        sources['fernie'] = {'source_id': 'fernie', 'source_name': 'Fernie Herbal Simples, second edition 1897', 'owner': 'William Thomas Fernie; Project Gutenberg transcription contributors', 'url': 'https://www.gutenberg.org/ebooks/19352', 'access_method': 'Public historical HTML; selected chapter prose', 'licence': 'PUBLIC_DOMAIN_HISTORICAL_TEXT', 'terms': 'https://www.gutenberg.org/policy/license.html', 'retrieval_date': now()[:10], 'redistribution_allowed': 'YES', 'commercial_restrictions': 'Historical public-domain authored text; local law applies', 'citation_requirement': 'Author, edition, year, Gutenberg source and transcribers', 'data_categories_used': ['143 historical chapters', 'source-asserted botanical-name references, not expert gold'], 'planned_categories': [], 'cache_policy': 'Selected attributed historical prose', 'notes': 'No modern notes or images. Source statements are not medical advice or validated botanical identities.', 'status': 'APPROVED'}
    sources['evidence_inference_annotations']['data_categories_used'] = ['52 earlier external audit cases', '1907 licensed annotation examples in article-disjoint training/validation/test splits']
    registry['sources'] = list(sources.values())
    releases['releases'] = list(existing.values())
    releases['generated_at'] = now()
    write_json(ROOT / 'data/source_registry.yaml', registry)
    write_json(ROOT / 'data/releases.json', releases)
    print('Registered', len(papers), 'article-rights records and ChEMBL/Fernie selections')


if __name__ == '__main__':
    main()
