"""Multilingual medicinal-plant name gazetteer from Wikidata (CC0), for names outside the curated snapshot."""
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, write_json, digest, now
from src.ingestion.client import ScientificClient

LANGUAGES = ['en', 'el', 'sq', 'it', 'de', 'fr', 'es', 'pt', 'tr', 'bg', 'sr', 'hr', 'ro', 'la', 'zh', 'hi', 'ar', 'ru']
# medicinal plant, medicine (Wikidata P366 "has use"); the query needs a GBIF taxon identifier.
QUERY = '''SELECT DISTINCT ?t ?sci ?gbif WHERE { ?t wdt:P846 ?gbif; wdt:P225 ?sci; wdt:P366 ?u .
VALUES ?u { wd:Q188840 wd:Q12140 } }'''


def main():
    client = ScientificClient(interval=0.25)
    url = 'https://query.wikidata.org/sparql?' + urlencode({'query': QUERY, 'format': 'json'})
    rows, provenance = client.json(url, max_bytes=60_000_000)
    taxa = {}
    for row in rows['results']['bindings']:
        name = row['sci']['value']
        if re.fullmatch(r'[A-Z][a-z-]+ [a-z-]+', name):
            taxa.setdefault(row['t']['value'].rsplit('/', 1)[1], {'name': name, 'gbif': row['gbif']['value']})
    print('species-rank records', len(taxa), flush=True)
    ids = sorted(taxa)
    for start in range(0, len(ids), 50):
        chunk = ids[start:start + 50]
        target = 'https://www.wikidata.org/w/api.php?' + urlencode({'action': 'wbgetentities', 'ids': '|'.join(chunk), 'props': 'labels|aliases|sitelinks', 'languages': '|'.join(LANGUAGES), 'sitefilter': 'enwiki', 'format': 'json'})
        body, _ = client.json(target)
        for qid, entity in body.get('entities', {}).items():
            row, names = taxa[qid], {}
            for language, label in entity.get('labels', {}).items():
                names.setdefault(label['value'], language)
            for language, values in entity.get('aliases', {}).items():
                for value in values:
                    names.setdefault(value['value'], language)
            row['names'] = [{'name': n, 'lang': l} for n, l in sorted(names.items()) if n.casefold() != row['name'].casefold() and 3 <= len(n) <= 60]
            row['enwiki'] = entity.get('sitelinks', {}).get('enwiki', {}).get('title')
        if start % 1000 == 0:
            print(start, flush=True)
    merged = {}
    for qid, row in taxa.items():
        item = merged.setdefault(row['name'], {'id': f"gbif:{row['gbif']}", 'name': row['name'], 'wikidata': qid, 'enwiki': row.get('enwiki'), 'names': []})
        known = {n['name'] for n in item['names']}
        item['names'] += [n for n in row.get('names', []) if n['name'] not in known]
    path = DATA / 'taxa_gazetteer.json'
    write_json(path, {'taxa': sorted(merged.values(), key=lambda t: t['name']), 'scope': 'Wikidata species with has-use medicinal plant/medicine and a GBIF identifier; names are retrieval hypotheses, not identifications.', 'licence': 'CC0-1.0', 'provenance': provenance})
    write_json(ROOT / 'data/gazetteer.lock.json', {'created_at': now(), 'file': 'data/demo/taxa_gazetteer.json', 'sha256': digest(path.read_bytes()), 'taxa': len(merged), 'languages': LANGUAGES, 'licence': 'CC0-1.0', 'url': 'https://query.wikidata.org/sparql'})
    print('Gazetteer taxa:', len(merged), 'names:', sum(len(t['names']) for t in merged.values()), flush=True)


if __name__ == '__main__':
    main()
