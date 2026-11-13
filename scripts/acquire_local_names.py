"""More local plant names for the reader: Wikidata labels in languages the gazetteer leaves out, and
Dalziel's 1916 Hausa botanical vocabulary (public domain, Project Gutenberg 74245).

These stay in the offline name lists and never join the gazetteer, so a word in ordinary prose is
not read as a plant because it is a plant's name in some other language.
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.acquire_duke_ethnobotany import reconcile
from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient

OUTPUT = DATA / 'local_names_wikidata.json'
LANGUAGES = {'tl': 'Tagalog', 'ceb': 'Cebuano', 'ilo': 'Ilocano', 'pam': 'Kapampangan', 'ha': 'Hausa', 'yo': 'Yoruba', 'ig': 'Igbo', 'sw': 'Swahili', 'zu': 'Zulu', 'am': 'Amharic', 'so': 'Somali', 'ms': 'Malay', 'id': 'Indonesian', 'jv': 'Javanese', 'vi': 'Vietnamese', 'th': 'Thai', 'km': 'Khmer', 'ta': 'Tamil', 'te': 'Telugu', 'ml': 'Malayalam', 'kn': 'Kannada', 'bn': 'Bengali', 'mr': 'Marathi', 'ne': 'Nepali', 'ur': 'Urdu', 'fa': 'Persian', 'nah': 'Nahuatl', 'qu': 'Quechua', 'ay': 'Aymara', 'gn': 'Guarani', 'haw': 'Hawaiian', 'mi': 'Maori', 'sm': 'Samoan', 'mk': 'Macedonian', 'sl': 'Slovene', 'hu': 'Hungarian', 'pl': 'Polish', 'cs': 'Czech', 'nl': 'Dutch', 'sv': 'Swedish', 'nb': 'Norwegian', 'fi': 'Finnish'}
DALZIEL = re.compile(r'^=([^=\n]+)=(?: \([^)\n]*\))?, ([A-Z][a-z]+ [a-z-]+),', re.M)


def main():
    client = ScientificClient(interval=0.2)
    gazetteer = read_json(DATA / 'taxa_gazetteer.json')['taxa']
    known = {t['wikidata']: t for t in gazetteer if t.get('wikidata')}
    ids = sorted(known)
    rows = []
    for start in range(0, len(ids), 50):
        chunk = ids[start:start + 50]
        target = 'https://www.wikidata.org/w/api.php?' + urlencode({'action': 'wbgetentities', 'ids': '|'.join(chunk), 'props': 'labels|aliases', 'languages': '|'.join(LANGUAGES), 'format': 'json'})
        body, _ = client.json(target)
        for qid, entity in body.get('entities', {}).items():
            taxon = known[qid]
            names = [(lang, label['value']) for lang, label in entity.get('labels', {}).items()]
            names += [(lang, value['value']) for lang, values in entity.get('aliases', {}).items() for value in values]
            for lang, name in names:
                if name.casefold() != taxon['name'].casefold() and not re.fullmatch(r'[A-Z][a-z-]+ [a-z-]+', name) and 3 <= len(name) <= 40:
                    rows.append({'name': name, 'language': LANGUAGES[lang], 'id': taxon['id'], 'accepted': taxon['name'], 'family': taxon.get('family', 'Unknown'), 'source': 'Wikidata'})
        if start % 1000 == 0:
            print(start, len(rows), flush=True)
    text, _ = client.get('https://www.gutenberg.org/cache/epub/74245/pg74245.txt', max_bytes=4_000_000)
    pairs = DALZIEL.findall(text.replace('\r\n', '\n'))

    def check(name):
        try:
            return name, reconcile(client, name)
        except Exception:
            return name, None

    with ThreadPoolExecutor(6) as pool:
        resolved = dict(pool.map(check, sorted({p for _, p in pairs})))
    for name, plant in pairs:
        taxon = resolved.get(plant)
        if taxon:
            rows.append({'name': name.strip(), 'language': 'Hausa', 'id': taxon['id'], 'accepted': taxon['name'], 'family': taxon['family'], 'source': 'Dalziel 1916'})
    write_json(OUTPUT, {'scope': 'Local plant names in languages outside the gazetteer. A name is a hypothesis to check against the passage.', 'licence': 'Wikidata CC0; Dalziel 1916 public domain', 'names': rows})
    write_json(ROOT / 'data/local_names_wikidata.lock.json', {'created_at': now(), 'file': 'data/demo/local_names_wikidata.json', 'sha256': digest(OUTPUT.read_bytes()), 'names': len(rows), 'languages': sorted(LANGUAGES.values()), 'dalziel_entries': len(pairs)})
    print('names', len(rows), flush=True)


if __name__ == '__main__':
    main()
