"""Which constituents of a plant have a recorded activity bearing on a health topic.

Uses Dr. Duke's FARMACY (plant to chemical) and AGGREGAC (chemical to activity) tables, USDA, CC0.
A chemical found in a large share of species is marked widespread, because a compound in nearly
every plant explains nothing about this one.
"""
import csv
import io
import re
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.acquire_duke_ethnobotany import ARCHIVE, DOI, archive, reconcile
from src.common import ROOT, DATA, digest, now, write_json
from src.evidence.independent_use import COMPOUND_ACTIVITIES
from src.ingestion.client import ScientificClient

OUTPUT = DATA / 'duke_chemistry.json'
WIDESPREAD = 0.08
KEPT = 6


def table(bundle, name):
    return list(csv.DictReader(io.StringIO(bundle.read(name).decode('latin-1'))))


def main():
    raw = archive()
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        taxa = {r['FNFNUM']: r['TAXON'].strip() for r in table(bundle, 'FNFTAX.csv')}
        holdings = table(bundle, 'FARMACY_NEW.csv')
        activity_rows = table(bundle, 'AGGREGAC.csv')
    topics_of = defaultdict(set)
    for topic, activities in COMPOUND_ACTIVITIES.items():
        for activity in activities:
            topics_of[activity.casefold()].add(topic)
    activity = defaultdict(lambda: defaultdict(set))
    for row in activity_rows:
        for topic in topics_of.get(row['ACTIVITY'].strip().casefold(), ()):
            activity[row['CHEM'].strip()][topic].add(row['ACTIVITY'].strip())
    client = ScientificClient(interval=0.06)
    names = sorted({n for n in taxa.values() if re.fullmatch(r'[A-Z][a-z-]+ [a-z-]+', n)})

    def check(name):
        try:
            return name, reconcile(client, name)
        except Exception:
            return name, None

    with ThreadPoolExecutor(6) as pool:
        resolved = dict(pool.map(check, names))
    plants, carriers = defaultdict(lambda: defaultdict(set)), defaultdict(set)
    for row in holdings:
        taxon = resolved.get(taxa.get(row['FNFNUM'], ''))
        if not taxon:
            continue
        chemical = row['CHEM'].strip()
        carriers[chemical].add(taxon['id'])
        plants[taxon['id']][chemical].add(row['PPCO'].strip())
    species = len(plants)
    common = {c for c, held in carriers.items() if len(held) / species >= WIDESPREAD}
    rows = []
    by_id = {t['id']: t for t in resolved.values() if t}
    for taxon_id, chemicals in plants.items():
        topics = defaultdict(list)
        for chemical, parts in chemicals.items():
            for topic, kinds in activity.get(chemical, {}).items():
                if chemical not in common:
                    topics[topic].append((len(carriers[chemical]), chemical, sorted(kinds)[0]))
        if topics:
            # The rarest constituents say the most about this plant; the count keeps the rest honest.
            rows.append({'id': taxon_id, 'name': by_id[taxon_id]['name'], 'topics': {t: {'count': len(found), 'rarest': [[c, k] for _, c, k in sorted(found)[:KEPT]]} for t, found in topics.items()}})
    write_json(OUTPUT, {'scope': "Dr. Duke's FARMACY and AGGREGAC tables. A recorded activity comes from any assay, dose or organism and says the chemical can do this, not that the plant does in people.", 'doi': DOI, 'licence': 'CC0-1.0', 'taxa': sorted(rows, key=lambda r: r['name'])})
    write_json(ROOT / 'data/duke_chemistry.lock.json', {'created_at': now(), 'archive': ARCHIVE, 'archive_sha256': digest(raw), 'file': 'data/demo/duke_chemistry.json', 'sha256': digest(OUTPUT.read_bytes()), 'licence': 'CC0-1.0', 'species_with_chemistry': species, 'species_with_topic_activity': len(rows), 'chemicals': len(carriers), 'widespread_chemicals': len(common), 'widespread_threshold': WIDESPREAD})
    print('species', species, 'with activity', len(rows), 'chemicals', len(carriers), 'widespread', len(common), flush=True)


if __name__ == '__main__':
    main()
