"""Small rights-filtered contemporary evidence snapshot for extended scientific taxa."""
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
from bs4 import BeautifulSoup
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, digest, now
from src.ingestion.client import ScientificClient


def main():
    taxa = read_json(DATA / 'taxa_extended.json')['taxa']
    original_ids = {p['id'] for p in read_json(DATA / 'papers.json')}
    client = ScientificClient()
    papers, searches = {}, []
    for t in taxa:
        query = f'"{t["name"]}" AND OPEN_ACCESS:Y AND HAS_ABSTRACT:Y AND (pain OR inflammation OR cough OR fever OR wound OR epilepsy OR sleep OR stomach)'
        url = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + urlencode({'query': query, 'format': 'json', 'resultType': 'core', 'pageSize': 12})
        result, provenance = client.json(url)
        selected = []
        for p in result.get('resultList', {}).get('result', []):
            licence = p.get('license', '').casefold().replace('-', ' ')
            abstract = BeautifulSoup(p.get('abstractText', ''), 'html.parser').get_text(' ', strip=True)
            title = BeautifulSoup(p.get('title', ''), 'html.parser').get_text(' ', strip=True)
            id = p.get('pmcid')
            if licence not in ('cc by', 'cc0') or not abstract or not id or p.get('isRetracted') == 'Y' or not re.search(r'\b' + re.escape(t['name']) + r'\b', title + ' ' + abstract, re.I):
                continue
            selected.append(id)
            if id not in original_ids:
                papers[id] = {'id': id, 'pmid': p.get('pmid'), 'doi': p.get('doi'), 'title': title, 'original_title': p.get('title', ''), 'abstract': abstract, 'year': p.get('pubYear'), 'authors': p.get('authorString', ''), 'publication_types': p.get('pubTypeList', {}).get('pubType', []), 'licence': licence, 'source_id': 'europe_pmc', 'url': f'https://europepmc.org/articles/{id}', 'provenance': provenance, 'query': query, 'retracted': False}
            if len(selected) == 3:
                break
        searches.append({'taxon_id': t['id'], 'query': query, 'selected_ids': selected, 'provenance': provenance})
        print(t['name'], len(selected), 'rights-approved exact-name abstracts', flush=True)
    path = DATA / 'papers_extended.json'
    write_json(path, {'papers': sorted(papers.values(), key=lambda p: p['id']), 'searches': searches, 'scope': 'Up to three relevance-ordered CC BY/CC0 abstracts per extended taxon; exact full name required in text; not an exhaustive systematic review or efficacy selection.'})
    write_json(ROOT / 'data/literature_expansion.lock.json', {'created_at': now(), 'file': 'data/demo/papers_extended.json', 'sha256': digest(path.read_bytes()), 'additional_papers': len(papers), 'taxa_searched': len(taxa), 'licence': 'PER_ARTICLE_CC_BY_OR_CC0', 'transform': 'Strip XML title/abstract markup; retain source identifiers and article rights; reject retractions; max three per taxon in API relevance order.'})
    print('Additional licensed papers:', len(papers), flush=True)


if __name__ == '__main__':
    main()
