"""Philippine plant names from Merrill's 1903 dictionary (public domain), reconciled to GBIF.

Merrill, E. D. A Dictionary of the Plant Names of the Philippine Islands. Bureau of Government
Laboratories Bulletin 8, Manila, 1903. Part I lists each local name with its language and plant.
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.acquire_duke_ethnobotany import reconcile
from src.common import ROOT, DATA, digest, now, write_json
from src.ingestion.client import ScientificClient
from src.ingestion.tls import tls_context

URL = 'https://archive.org/download/adictionaryplan00merrgoog/adictionaryplan00merrgoog_djvu.txt'
OUTPUT = DATA / 'merrill_1903_names.json'
LANGUAGES = {'T': 'Tagalog', 'V': 'Visayan', 'B': 'Bicol', 'Pamp': 'Pampangan', 'Il': 'Ilocano', 'II': 'Ilocano', 'Z': 'Zambal', 'Ig': 'Igorot', 'Pang': 'Pangasinan', 'Sp': 'Spanish', 'Cag': 'Cagayan', 'Mal': 'Malay', 'Moro': 'Moro'}
ENTRY = re.compile(r"^(?P<name>[^\s,.]{2,}(?: [^\s,.]{2,}){0,2})[,.]?\s*(?P<languages>.*?)\s*(?P<genus>[A-Z][a-z]{3,}) (?P<species>[a-z-]{3,})\b")
OCR_LETTERS = str.maketrans({'6': 'o', '0': 'o', '1': 'i', '^': 'i', '(': 'u', ')': '', ']': 'n', '[': '', '|': 'i', '&': 'g', 'X': 'a'})
OCR_PAIRS = re.compile(r'tJ|t\)|Xj|<3')


def clean_name(printed):
    """Accents were scanned as capitals, digits or marks: "GomamIla", "Ab6bo" become plain letters."""
    return re.sub(r"[^\w' -]", '', OCR_PAIRS.sub(lambda m: 'o' if m.group() == '<3' else 'u', printed).translate(OCR_LETTERS)).strip(" -'").capitalize()


def parse(text):
    start = text.index('P^RT I.')
    rows = []
    for line in text[start:text.index('PART II.', start)].splitlines():
        match = ENTRY.match(line.strip())
        if not match:
            continue
        name = clean_name(match['name'])
        if len(name) < 4 or not re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+)*", name):
            continue
        languages = sorted({LANGUAGES[w] for w in re.findall(r'[A-Z][a-zI]*', match['languages']) if w in LANGUAGES})
        rows.append({'name': name, 'languages': languages, 'printed_plant': f"{match['genus']} {match['species']}"})
    return rows


def main():
    request = Request(URL, headers={'User-Agent': 'FoliaTrace/0.5 (noncommercial research prototype)'})
    with urlopen(request, timeout=120, context=tls_context()) as response:
        raw = response.read()
    rows = parse(raw.decode('utf8'))
    client = ScientificClient(interval=0.06)
    plants = sorted({r['printed_plant'] for r in rows})

    def check(name):
        try:
            return name, reconcile(client, name)
        except Exception:
            return name, None

    with ThreadPoolExecutor(6) as pool:
        resolved = dict(pool.map(check, plants))
    kept = [{**r, 'id': resolved[r['printed_plant']]['id'], 'accepted': resolved[r['printed_plant']]['name'], 'family': resolved[r['printed_plant']]['family']} for r in rows if resolved.get(r['printed_plant'])]
    write_json(OUTPUT, {'scope': 'Local name, language and plant as Merrill printed them. OCR text; a name is a hypothesis to check against the passage.', 'citation': 'Merrill ED. A Dictionary of the Plant Names of the Philippine Islands. Bureau of Government Laboratories Bulletin 8. Manila; 1903.', 'url': 'https://archive.org/details/adictionaryplan00merrgoog', 'licence': 'Public domain (1903, United States government publication)', 'names': kept})
    write_json(ROOT / 'data/merrill_1903_names.lock.json', {'created_at': now(), 'source': URL, 'source_sha256': digest(raw), 'file': 'data/demo/merrill_1903_names.json', 'sha256': digest(OUTPUT.read_bytes()), 'entries_parsed': len(rows), 'entries_kept': len(kept), 'plants_parsed': len(plants), 'plants_reconciled': sum(1 for t in resolved.values() if t)})
    print('parsed', len(rows), 'kept', len(kept), 'plants', len(plants), 'reconciled', sum(1 for t in resolved.values() if t), flush=True)


if __name__ == '__main__':
    main()
