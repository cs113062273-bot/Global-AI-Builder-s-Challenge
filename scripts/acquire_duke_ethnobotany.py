"""Dr. Duke's ethnobotanical records (USDA, CC0) reconciled to GBIF accepted species.

Each record keeps the plant, the recorded activity, the place, the local name and the citation
exactly as Duke published them. Only the accepted species is added, so older names stay readable.
"""
import csv
import io
import re
import sys
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, digest, now, write_json
from src.ingestion.client import ScientificClient
from src.ingestion.tls import tls_context

ARCHIVE = 'https://ndownloader.figshare.com/files/43363335'
DOI = '10.15482/USDA.ADC/1239279'
GBIF = 'https://api.gbif.org/v1/species/match?'
SEARCH = 'https://api.gbif.org/v1/species/search?'
BACKBONE = 'd7dddbf4-2cf0-4f39-9b2a-bb099caae36c'
OUTPUT = DATA / 'duke_ethnobotany.json'
# Duke files several empty rows under "Elsewhere"; a country is only a place when it names one.
NOT_A_PLACE = {'', 'Elsewhere', 'English', 'French', 'German', 'Spanish', 'Italian', 'Latin', 'Sanskrit', 'Arabic', 'Hindi', 'Dutch', 'Portuguese'}


def archive():
    request = Request(ARCHIVE, headers={'User-Agent': 'FoliaTrace/0.5 (noncommercial research prototype)'})
    with urlopen(request, timeout=120, context=tls_context()) as response:
        return response.read()


def accepted(client, name):
    match, _ = client.json(GBIF + urlencode({'name': name, 'kingdom': 'Plantae', 'strict': 'true'}))
    if match.get('matchType') != 'EXACT' or match.get('kingdom') != 'Plantae' or match.get('rank') != 'SPECIES':
        return None
    key = match.get('acceptedUsageKey') or match.get('speciesKey') or match.get('usageKey')
    return {'id': f'gbif:{key}', 'name': match.get('species') or match.get('canonicalName'), 'family': match.get('family', 'Unknown')}


def reconcile(client, name):
    """Exact first. Then a near spelling, and a homonym whose accepted name keeps the same epithet,
    unless most of GBIF's records for the wording keep the printed genus: "Holarrhena
    antidysenterica" is kurchi, H. pubescens, not Wrightia."""
    found = accepted(client, name)
    if found or name.endswith(' sp'):
        return found
    match, _ = client.json(GBIF + urlencode({'name': name, 'kingdom': 'Plantae'}))
    if match.get('kingdom') == 'Plantae' and match.get('rank') == 'SPECIES' and match.get('matchType') == 'FUZZY' and match.get('confidence', 0) >= 92 and match['canonicalName'][0] == name[0]:
        return {'id': f"gbif:{match.get('acceptedUsageKey') or match.get('speciesKey') or match['usageKey']}", 'name': match.get('species') or match['canonicalName'], 'family': match.get('family', 'Unknown')}
    rows, _ = client.json(SEARCH + urlencode({'q': name, 'datasetKey': BACKBONE, 'rank': 'SPECIES', 'limit': 12}))
    epithet = name.split()[1]
    synonyms = [r for r in rows.get('results', []) if r.get('canonicalName') == name and r.get('kingdom') == 'Plantae' and r.get('acceptedKey')]
    kept = [r for r in synonyms if epithet in r.get('accepted', '').split()[:2]]
    if not kept:
        return None
    key, count = Counter(r['acceptedKey'] for r in synonyms).most_common(1)[0]
    held = next(r for r in synonyms if r['acceptedKey'] == key)
    if count > len(synonyms) / 2 and held['accepted'].split()[0] == name.split()[0]:
        kept = [held]
    return {'id': f"gbif:{kept[0]['acceptedKey']}", 'name': ' '.join(kept[0]['accepted'].split()[:2]), 'family': kept[0].get('family', 'Unknown')}


def main():
    raw = archive()
    archive_sha = digest(raw)
    print('archive', archive_sha, len(raw), flush=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        records = list(csv.DictReader(io.StringIO(bundle.read('ETHNOBOT.csv').decode('latin-1'))))
    names = sorted({r['TAXON'].strip() for r in records if re.fullmatch(r'[A-Z][a-z-]+ [a-z-]+', r['TAXON'].strip())})
    print('records', len(records), 'binomials', len(names), flush=True)
    client = ScientificClient(interval=0.06)

    def check(name):
        try:
            return name, reconcile(client, name)
        except Exception as error:
            return name, {'error': str(error)[:80]}

    resolved = {}
    with ThreadPoolExecutor(6) as pool:
        for done, (name, taxon) in enumerate(pool.map(check, names), 1):
            resolved[name] = taxon
            if done % 1000 == 0:
                print(done, flush=True)
    failed = [n for n, t in resolved.items() if isinstance(t, dict) and 'error' in t]
    print('lookup failures', len(failed), flush=True)
    species = {}
    for row in records:
        taxon = resolved.get(row['TAXON'].strip())
        if not taxon or 'error' in taxon:
            continue
        item = species.setdefault(taxon['id'], {'id': taxon['id'], 'name': taxon['name'], 'family': taxon['family'], 'printed': [], 'records': []})
        if row['TAXON'].strip() not in item['printed']:
            item['printed'].append(row['TAXON'].strip())
        place = row['COUNTRY'].strip()
        item['records'].append([row['ACTIVITY'].strip(), place if place not in NOT_A_PLACE else '', row['CNAME'].strip(), row['REFERENCE'].strip()])
    taxa = sorted(species.values(), key=lambda t: t['name'])
    write_json(OUTPUT, {'scope': "Dr. Duke's ETHNOBOT table: [activity, place, local name, reference] per accepted species. Records say a use was reported, never that it works.", 'doi': DOI, 'licence': 'CC0-1.0', 'taxa': taxa})
    write_json(ROOT / 'data/duke_ethnobotany.lock.json', {'created_at': now(), 'source': f'https://doi.org/{DOI}', 'archive': ARCHIVE, 'archive_sha256': archive_sha, 'file': 'data/demo/duke_ethnobotany.json', 'sha256': digest(OUTPUT.read_bytes()), 'licence': 'CC0-1.0', 'records_published': len(records), 'records_kept': sum(len(t['records']) for t in taxa), 'binomials': len(names), 'not_a_gbif_plant_species': sum(1 for t in resolved.values() if t is None), 'lookup_failures': len(failed), 'accepted_species': len(taxa)})
    print('species', len(taxa), 'records', sum(len(t['records']) for t in taxa), flush=True)


if __name__ == '__main__':
    main()
