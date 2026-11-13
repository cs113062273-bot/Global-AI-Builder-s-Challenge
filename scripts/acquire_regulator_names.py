"""Local names for every species with an EU herbal monograph, from Wikidata (CC0).

The gazetteer takes species that Wikidata tags as medicinal plants, and that tag is missing from
Arnica montana, Primula veris, Silybum marianum and others that European herbals name most. This
file takes the same labels for the monograph species by their GBIF identifier, in the same shape.
"""
import json
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.acquire_global_gazetteer import LANGUAGES
from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient

OUTPUT = DATA / 'regulator_names.json'


def main():
    client = ScientificClient(interval=0.25)
    species = {s['id'].split(':', 1)[1]: s['name'] for plant in read_json(DATA / 'ema_herbal.json')['plants'] for s in plant['species']}
    found, provenance = {}, None
    for key in sorted(species):
        # The search index answers one statement lookup without the query service's rate limits.
        body, provenance = client.json('https://www.wikidata.org/w/api.php?' + urlencode({'action': 'query', 'list': 'search', 'srsearch': f'haswbstatement:P846={key}', 'srlimit': 2, 'format': 'json'}))
        hits = body.get('query', {}).get('search', [])
        if len(hits) == 1:
            found[hits[0]['title']] = key
    print('monograph species', len(species), 'on Wikidata', len(found), flush=True)
    taxa = {}
    ids = sorted(found)
    for start in range(0, len(ids), 50):
        target = 'https://www.wikidata.org/w/api.php?' + urlencode({'action': 'wbgetentities', 'ids': '|'.join(ids[start:start + 50]), 'props': 'labels|aliases|sitelinks', 'languages': '|'.join(LANGUAGES), 'sitefilter': 'enwiki', 'format': 'json'})
        body, _ = client.json(target)
        for qid, entity in body.get('entities', {}).items():
            name, names = species[found[qid]], {}
            for language, label in entity.get('labels', {}).items():
                names.setdefault(label['value'], language)
            for language, values in entity.get('aliases', {}).items():
                for value in values:
                    names.setdefault(value['value'], language)
            item = taxa.setdefault(name, {'id': f'gbif:{found[qid]}', 'name': name, 'wikidata': qid, 'enwiki': entity.get('sitelinks', {}).get('enwiki', {}).get('title'), 'names': []})
            known = {n['name'] for n in item['names']}
            item['names'] += [{'name': n, 'lang': l} for n, l in sorted(names.items()) if n.casefold() != name.casefold() and 3 <= len(n) <= 60 and n not in known]
    write_json(OUTPUT, {'taxa': sorted(taxa.values(), key=lambda t: t['name']), 'scope': 'Wikidata labels for species with an EU herbal monograph; names are retrieval hypotheses, not identifications.', 'licence': 'CC0-1.0', 'provenance': provenance})
    write_json(ROOT / 'data/regulator_names.lock.json', {'created_at': now(), 'file': 'data/demo/regulator_names.json', 'sha256': digest(OUTPUT.read_bytes()), 'taxa': len(taxa), 'languages': LANGUAGES, 'licence': 'CC0-1.0', 'url': 'https://query.wikidata.org/sparql'})
    print('taxa', len(taxa), 'names', sum(len(t['names']) for t in taxa.values()), flush=True)


if __name__ == '__main__':
    main()
