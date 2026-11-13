"""Attribute expanded GBIF/Europe PMC records and independent retrieval benchmark."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, now


def main():
    releases = read_json(ROOT / 'data/releases.json')
    entries = {r['id']: r for r in releases['releases']}
    chapters = read_json(DATA / 'fernie_passages.json')
    row = entries['fernie-19352-full-chapters']
    row['title'] = f'Herbal Simples, William Thomas Fernie, second edition (1897), {len(chapters)} separately delimited chapter prose selections'
    row['scope'] = 'Historical text only. Corrected h3 plus spaced-paragraph chapter boundaries, including cross-reference separators; no images or modern notes. Original source spans and edition context retained.'
    lock = read_json(ROOT / 'data/taxonomy_expansion.lock.json')
    entries['gbif-scientific-expansion'] = {'id': 'gbif-scientific-expansion', 'source_id': 'gbif', 'title': f"{lock['additional_taxa']} additional accepted GBIF scientific taxa and selected English vernaculars", 'licence': 'CC-BY-4.0', 'url': lock['url'], 'retrieved_at': lock['created_at'], 'scope': 'Strict exact scientific-name source-string matches and separately fetched accepted usages. No historical heading imported as alias; regional common-name collision data are unavailable for these additions.'}
    for p in read_json(DATA / 'papers_extended.json')['papers']:
        entries['extended-' + p['id']] = {'id': 'extended-' + p['id'], 'source_id': 'europe_pmc', 'title': p['title'], 'authors': p['authors'], 'licence': p['licence'], 'url': p['url'], 'retrieved_at': p['provenance']['retrieved_at'], 'rights_evidence': p['provenance']['url'], 'allowed_fields': ['title', 'abstract', 'bibliographic identifiers', 'publication types'], 'scope': 'Selected original article title and abstract under article CC BY/CC0 licence reported by Europe PMC. No full article or figures redistributed; article-specific rights retained.'}
    scifact = read_json(ROOT / 'benchmark/scifact/manifest.json')
    entries['scifact-claims'] = {'id': 'scifact-claims', 'source_id': 'scifact', 'title': scifact['citation'], 'authors': scifact['authors'], 'licence': 'CC-BY-4.0', 'url': 'https://github.com/allenai/scifact', 'retrieved_at': scifact['created_at'], 'scope': 'Published scientific claims and evidence annotations; retained upstream train/dev split. Existing human labels, not annotation performed by FoliaTrace. Licence: ' + scifact['rights_url']}
    entries['scifact-corpus'] = {'id': 'scifact-corpus', 'source_id': 'scifact', 'title': 'SciFact corpus of 5,183 scientific abstracts from S2ORC', 'authors': scifact['authors'], 'licence': 'ODC-By-1.0', 'url': scifact['url'], 'retrieved_at': scifact['created_at'], 'scope': 'Selected upstream database retained for independent retrieval evaluation, separate from the research evidence snapshot. Database attribution and upstream abstract rights apply; not relicensed by MIT code. Rights: ' + scifact['rights_url']}
    releases['releases'] = list(entries.values())
    releases['generated_at'] = now()
    write_json(ROOT / 'data/releases.json', releases)
    registry = read_json(ROOT / 'data/source_registry.yaml')
    registry['sources'] = [s for s in registry['sources'] if s['source_id'] != 'scifact']
    registry['sources'].append({'source_id': 'scifact', 'source_name': 'SciFact, Fact or Fiction: Verifying Scientific Claims', 'owner': scifact['authors'], 'url': 'https://github.com/allenai/scifact', 'access_method': 'Official versioned archive with SHA-256', 'licence': 'CC-BY-4.0 claims/annotations; ODC-By-1.0 corpus database', 'terms': scifact['rights_url'], 'retrieval_date': now()[:10], 'redistribution_allowed': 'YES', 'commercial_restrictions': 'Follow source-specific attribution and database rights', 'citation_requirement': scifact['citation'] + '; Wadden et al., EMNLP 2020', 'data_categories_used': ['5183 abstract database', 'published claim/evidence relevance labels'], 'planned_categories': [], 'cache_policy': 'Checksum-pinned attributed benchmark snapshot; no model-generated labels', 'notes': 'External biomedical retrieval component only; not traditional-use extraction gold or clinical efficacy.', 'status': 'APPROVED'})
    for s in registry['sources']:
        if s['source_id'] == 'fernie':
            s['data_categories_used'] = [str(len(chapters)) + ' separately delimited historical chapters', 'source-asserted botanical wording, not expert gold']
    write_json(ROOT / 'data/source_registry.yaml', registry)
    print('Registered source-boundary correction, extended taxonomy/literature, and independent SciFact rights')


if __name__ == '__main__':
    main()
