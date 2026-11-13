"""Modern candidates for every plant named by a chapter heading, with regional occurrence counts."""
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, digest, now
from src.ingestion.client import ScientificClient
from src.nlp.extract import normalize
from src.nlp.headings import heading_names

BACKBONE = 'd7dddbf4-2cf0-4f39-9b2a-bb099caae36c'
PLANTAE = 6
REGIONS = ['GB', 'IE', 'FR', 'DE', 'GR', 'IT']


def gbif(client, path, **params):
    return client.json(f'https://api.gbif.org/v1/{path}' + ('?' + urlencode(params) if params else ''))


def occurrences(client, key, country):
    body, _ = gbif(client, 'occurrence/search', taxonKey=key, country=country, limit=0)
    return body.get('count', 0)


def vernacular_candidates(client, name):
    body, _ = gbif(client, 'species/search', q=name, qField='VERNACULAR', rank='SPECIES', highertaxonKey=PLANTAE, datasetKey=BACKBONE, status='ACCEPTED', limit=60)
    return [row for row in body.get('results', []) if row.get('kingdom') == 'Plantae']


def heading_hits(client, by_alias, lexicon, heading):
    hits = {}
    keys = {normalize(f) for f in heading['forms']}
    for key in keys:
        for species in lexicon.get(key, []):
            hits[species] = 'HISTORICAL_NAME_LEXICON'
        for species in by_alias.get(key, ()):
            hits.setdefault(species, 'WIKIDATA_NAME')
    for form in heading['forms'][:3]:
        for row in vernacular_candidates(client, form):
            names = {normalize(v.get('vernacularName', '')) for v in row.get('vernacularNames', []) if v.get('language') in ('eng', 'en', '')}
            if names & keys or any(n in {f'common {k}' for k in keys} for n in names):
                hits.setdefault(row['canonicalName'], 'GBIF_VERNACULAR')
    return hits


def taxon_record(client, species, via, known):
    for attempt in range(3):
        try:
            return fetch_taxon(client, species, via, known)
        except Exception as error:
            print('retry', species, type(error).__name__, flush=True)
    return None


def fetch_taxon(client, species, via, known):
    match, _ = gbif(client, 'species/match', name=species, kingdom='Plantae', strict='true')
    key = match.get('acceptedUsageKey') or match.get('usageKey')
    if not key or match.get('rank') != 'SPECIES':
        return None
    record, provenance = gbif(client, f'species/{key}')
    if record.get('rank') != 'SPECIES':
        return None
    identifier = f'gbif:{key}'
    counts = {c: occurrences(client, key, c) for c in REGIONS}
    common, _ = gbif(client, f'species/{key}/vernacularNames', limit=300)
    names = sorted({v['vernacularName'] for v in common.get('results', []) if v.get('language') in ('eng', 'en') and 4 <= len(v.get('vernacularName', '')) <= 40})
    synonyms, _ = gbif(client, f'species/{key}/synonyms', limit=40)
    aliases = [{'name': record['canonicalName'], 'kind': 'ACCEPTED_NAME', 'url': f'https://www.gbif.org/species/{key}'}]
    aliases += [{'name': s['canonicalName'], 'kind': 'SYNONYM', 'url': f"https://www.gbif.org/species/{s['key']}"} for s in synonyms.get('results', []) if s.get('canonicalName') and s.get('rank') == 'SPECIES'][:30]
    aliases += [{'name': n, 'kind': 'VERNACULAR', 'url': f'https://api.gbif.org/v1/species/{key}/vernacularNames?limit=300'} for n in names]
    return {'id': identifier, 'name': record['canonicalName'], 'scientific_name': record['scientificName'], 'rank': 'SPECIES', 'family': record.get('family', 'Unknown'), 'genus': record.get('genus', record['canonicalName'].split()[0]), 'status': record.get('taxonomicStatus', 'ACCEPTED'), 'aliases': aliases, 'licence': 'CC-BY-4.0', 'provenance': provenance, 'occurrence_counts': counts, 'candidate_sources': sorted(via), 'already_in_curated_snapshot': identifier in known, 'scope': 'Modern candidate for a heading name; a name match is not a historical identification.'}


def main():
    client = ScientificClient(interval=0.08)
    passages = read_json(DATA / 'passages.json') + read_json(DATA / 'fernie_passages.json')
    known = {t['id'] for t in read_json(DATA / 'taxa.json')} | {t['id'] for t in read_json(DATA / 'taxa_extended.json')['taxa']}
    gazetteer = read_json(DATA / 'taxa_gazetteer.json')['taxa']
    lexicon_path = ROOT / 'data/historical_names.json'
    lexicon = {normalize(k): v['species'] for k, v in read_json(lexicon_path)['names'].items()} if lexicon_path.exists() else {}
    by_alias = defaultdict(set)
    for row in gazetteer:
        by_alias[normalize(row['name'])].add(row['name'])
        for name in row['names']:
            if name['lang'] in ('en', 'la'):
                by_alias[normalize(name['name'])].add(row['name'])
    headings = [(p, h) for p in passages for h in heading_names(p['title'])]
    wanted, decisions = defaultdict(set), []
    with ThreadPoolExecutor(6) as pool:
        for (passage, heading), hits in zip(headings, pool.map(lambda row: heading_hits(client, by_alias, lexicon, row[1]), headings)):
            decisions.append({'source_id': passage['id'], 'heading': heading['name'], 'hits': hits})
            for species, via in hits.items():
                wanted[species].add(via)
    print('headings', len(headings), 'with hits', sum(bool(d['hits']) for d in decisions), 'candidate species', len(wanted), flush=True)
    with ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(lambda item: taxon_record(client, item[0], item[1], known), sorted(wanted.items())))
    unique = {}
    for row in rows:
        if row:
            unique.setdefault(row['id'], row)
    path = DATA / 'taxa_core.json'
    write_json(path, {'taxa': sorted(unique.values(), key=lambda t: t['name']), 'decisions': decisions, 'scope': 'Candidates for plant names announced by chapter headings; GBIF backbone records, regional occurrence counts and English vernacular names.'})
    write_json(ROOT / 'data/core_taxa.lock.json', {'created_at': now(), 'file': 'data/demo/taxa_core.json', 'sha256': digest(path.read_bytes()), 'taxa': len(unique), 'licence': 'CC-BY-4.0', 'url': 'https://www.gbif.org/dataset/' + BACKBONE})
    print('Core taxa:', len(unique), flush=True)


if __name__ == '__main__':
    main()
