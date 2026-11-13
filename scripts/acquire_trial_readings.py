"""Attach verified bibliographic metadata to explicitly AI-assisted trial-reading notes.

No source abstract/full text is redistributed. Factual notes are selected readings,
not machine extraction labels, clinical recommendations or a systematic synthesis.
"""
import argparse
from pathlib import Path
import sys
from urllib.parse import urlencode
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    sets = []
    client = ScientificClient(offline=args.offline)
    for path in sorted((ROOT / 'data/reading_notes').glob('*.json')):
        notes = read_json(path)
        query = '(' + ' OR '.join('EXT_ID:' + s['pmid'] for s in notes['studies']) + ') AND SRC:MED'
        url = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + urlencode({'query': query, 'format': 'json', 'resultType': 'core', 'pageSize': len(notes['studies'])})
        response, provenance = client.json(url)
        records = {p['pmid']: p for p in response.get('resultList', {}).get('result', [])}
        for study in notes['studies']:
            paper = records.get(study['pmid'])
            if not paper or paper.get('doi', '').casefold() != study['expected_doi'].casefold() or paper.get('isRetracted') == 'Y':
                raise ValueError('Missing, retracted or mismatched trial record: ' + study['pmid'])
            study['publication'] = {
                'id': 'pubmed:' + study['pmid'], 'pmid': study['pmid'], 'pmcid': paper.get('pmcid'),
                'doi': paper['doi'], 'title': BeautifulSoup(paper['title'], 'html.parser').get_text(' ', strip=True),
                'authors': paper.get('authorString', ''), 'year': paper.get('pubYear'),
                'url': 'https://pubmed.ncbi.nlm.nih.gov/' + study['pmid'] + '/',
                'indexed_article_licence': paper.get('license') or 'Not supplied by index',
                'bundled_source_prose': False, 'provenance': provenance,
            }
        notes['note_source'] = {'path': path.relative_to(ROOT).as_posix(), 'sha256': digest(path.read_bytes())}
        sets.append(notes)
        print(notes['id'], len(notes['studies']), 'attributed factual reading notes; no article prose')
    output = DATA / 'trial_readings.json'
    write_json(output, {'schema_version': '1.0', 'generated_at': now(), 'sets': sets})
    write_json(ROOT / 'data/trial_readings.lock.json', {
        'schema_version': '1.0', 'path': output.relative_to(ROOT).as_posix(), 'sha256': digest(output.read_bytes()),
        'scope': 'Selected AI-assisted factual trial-reading notes plus verified bibliographic metadata; no source prose, independent labels or systematic review.',
    })


if __name__ == '__main__':
    main()
