"""Local names for the core species, from Wikidata (CC0).

The curated and core species (peppermint, dog rose, rue) are the plants herbals name most, yet they
carried English names only: the gazetteer took species Wikidata tags as medicinal plants, and the
monograph list took EU monograph species. Blind round 10 missed "borsmenta" and "шипинка" for that
reason. This takes their labels by GBIF identifier, in every language the other name tables use.
English and Latin are left out: the curated English names were checked against the corpus.
"""
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.acquire_global_gazetteer import LANGUAGES as GAZETTEER_LANGUAGES
from scripts.acquire_more_languages import LANGUAGES as MORE_LANGUAGES, FILED_AS
from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient

LANGUAGES = [l for l in GAZETTEER_LANGUAGES if l not in ('en', 'la')] + MORE_LANGUAGES
OUTPUT = DATA / 'core_species_names.json'


def main():
    client = ScientificClient(interval=0.25)
    species = {}
    for source in ('taxa.json', 'taxa_extended.json', 'taxa_core.json'):
        rows = read_json(DATA / source)
        for taxon in rows['taxa'] if isinstance(rows, dict) else rows:
            species.setdefault(taxon['id'].split(':', 1)[1], taxon['name'])
    found, provenance = {}, None
    for key in sorted(species):
        body, provenance = client.json('https://www.wikidata.org/w/api.php?' + urlencode({'action': 'query', 'list': 'search', 'srsearch': f'haswbstatement:P846={key}', 'srlimit': 2, 'format': 'json'}))
        hits = body.get('query', {}).get('search', [])
        if len(hits) == 1:
            found[hits[0]['title']] = key
    print('core species', len(species), 'on Wikidata', len(found), flush=True)
    taxa, ids = {}, sorted(found)
    for start in range(0, len(ids), 50):
        target = 'https://www.wikidata.org/w/api.php?' + urlencode({'action': 'wbgetentities', 'ids': '|'.join(ids[start:start + 50]), 'props': 'labels|aliases|sitelinks', 'languages': '|'.join(LANGUAGES), 'sitefilter': 'enwiki', 'format': 'json'})
        body, _ = client.json(target)
        for qid, entity in body.get('entities', {}).items():
            name, names = species[found[qid]], {}
            for language, label in entity.get('labels', {}).items():
                names.setdefault(label['value'], FILED_AS.get(language, language))
            for language, values in entity.get('aliases', {}).items():
                for value in values:
                    names.setdefault(value['value'], FILED_AS.get(language, language))
            kept = [{'name': n, 'lang': l} for n, l in sorted(names.items()) if n.casefold() != name.casefold() and 3 <= len(n) <= 60]
            if kept:
                taxa[name] = {'id': f'gbif:{found[qid]}', 'name': name, 'wikidata': qid, 'enwiki': entity.get('sitelinks', {}).get('enwiki', {}).get('title'), 'names': kept}
    write_json(OUTPUT, {'taxa': sorted(taxa.values(), key=lambda t: t['name']), 'scope': 'Wikidata labels for the curated and core species, outside English and Latin; names are retrieval hypotheses, not identifications.', 'licence': 'CC0-1.0', 'provenance': provenance})
    write_json(ROOT / 'data/core_species_names.lock.json', {'created_at': now(), 'file': 'data/demo/core_species_names.json', 'sha256': digest(OUTPUT.read_bytes()), 'taxa': len(taxa), 'languages': LANGUAGES, 'filed_as': FILED_AS, 'licence': 'CC0-1.0', 'url': 'https://www.wikidata.org/w/api.php'})
    print('taxa', len(taxa), 'names', sum(len(t['names']) for t in taxa.values()), flush=True)


if __name__ == '__main__':
    main()
