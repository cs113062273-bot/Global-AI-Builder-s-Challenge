"""Wikidata labels in more European languages for every gazetteer and monograph species (CC0).

The gazetteer took 18 languages. Text pasted in Macedonian, Slovene, Polish, Czech, Slovak, Hungarian,
Dutch or Ukrainian found no plant at all in blind round 9. The species and their Wikidata items are
unchanged; this fetches the same labels and aliases in those languages, in the gazetteer's shape.
Bosnian and Serbo-Croatian labels are filed under hr, the table Serbian and Croatian Latin text uses.
"""
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient

LANGUAGES = ['mk', 'sl', 'pl', 'cs', 'sk', 'hu', 'nl', 'uk', 'bs', 'sh']
FILED_AS = {'bs': 'hr', 'sh': 'hr'}
OUTPUT = DATA / 'more_language_names.json'


def main():
    client = ScientificClient(interval=0.25)
    species = {}
    for source in ('taxa_gazetteer.json', 'regulator_names.json'):
        for taxon in read_json(DATA / source)['taxa']:
            species.setdefault(taxon['wikidata'], {k: taxon[k] for k in ('id', 'name', 'wikidata', 'enwiki')})
    ids, taxa, provenance = sorted(species), {}, None
    for start in range(0, len(ids), 50):
        target = 'https://www.wikidata.org/w/api.php?' + urlencode({'action': 'wbgetentities', 'ids': '|'.join(ids[start:start + 50]), 'props': 'labels|aliases', 'languages': '|'.join(LANGUAGES), 'format': 'json'})
        body, provenance = client.json(target)
        for qid, entity in body.get('entities', {}).items():
            row, names = species.get(qid), {}
            if not row:
                continue
            for language, label in entity.get('labels', {}).items():
                names.setdefault(label['value'], FILED_AS.get(language, language))
            for language, values in entity.get('aliases', {}).items():
                for value in values:
                    names.setdefault(value['value'], FILED_AS.get(language, language))
            kept = [{'name': n, 'lang': l} for n, l in sorted(names.items()) if n.casefold() != row['name'].casefold() and 3 <= len(n) <= 60]
            if kept:
                taxa[row['name']] = {**row, 'names': kept}
        if start % 2000 == 0:
            print(start, len(taxa), flush=True)
    write_json(OUTPUT, {'taxa': sorted(taxa.values(), key=lambda t: t['name']), 'scope': 'Wikidata labels in further European languages for the gazetteer and EU monograph species; names are retrieval hypotheses, not identifications.', 'licence': 'CC0-1.0', 'provenance': provenance})
    write_json(ROOT / 'data/more_language_names.lock.json', {'created_at': now(), 'file': 'data/demo/more_language_names.json', 'sha256': digest(OUTPUT.read_bytes()), 'taxa': len(taxa), 'languages': LANGUAGES, 'filed_as': FILED_AS, 'licence': 'CC0-1.0', 'url': 'https://www.wikidata.org/w/api.php'})
    print('taxa', len(taxa), 'names', sum(len(t['names']) for t in taxa.values()), flush=True)


if __name__ == '__main__':
    main()
