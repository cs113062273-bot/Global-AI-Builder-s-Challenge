"""Reconcile scientific strings in source prose; never import benchmark references."""
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, digest, now
from src.ingestion.client import ScientificClient


def main():
    client = ScientificClient()
    observations = defaultdict(list)
    for source in read_json(DATA / 'fernie_passages.json'):
        for m in re.finditer(r'\(\s*([A-Z][a-z]{2,}\s+[a-z]{3,}(?:-[a-z]+)*)', source['text']):
            observations[m[1]].append({'source_id': source['id'], 'start': m.start(1), 'end': m.end(1), 'text': m[1]})
    original = {t['id'] for t in read_json(DATA / 'taxa.json')}
    taxa, decisions = {}, []
    for name, spans in sorted(observations.items()):
        url = 'https://api.gbif.org/v1/species/match?' + urlencode({'name': name, 'kingdom': 'Plantae', 'strict': 'true'})
        match, provenance = client.json(url)
        accepted = match.get('acceptedUsageKey') or match.get('usageKey')
        exact = match.get('matchType') == 'EXACT' and match.get('kingdom') == 'Plantae' and match.get('rank') == 'SPECIES'
        decision = {'query': name, 'source_spans': spans, 'match_type': match.get('matchType'), 'status': 'ACCEPTED_EXACT' if exact else 'WITHHELD_NONEXACT_OR_NONPLANT', 'provenance': provenance}
        if exact and accepted:
            taxon, tp = client.json(f'https://api.gbif.org/v1/species/{accepted}')
            if taxon.get('taxonomicStatus') != 'ACCEPTED' or taxon.get('rank') != 'SPECIES':
                decision['status'] = 'WITHHELD_ACCEPTED_RECORD_NOT_SPECIES'
            else:
                id = f'gbif:{accepted}'
                decision['taxon_id'] = id
                if id not in original:
                    row = taxa.setdefault(id, {'id': id, 'name': taxon['canonicalName'], 'scientific_name': taxon['scientificName'], 'rank': 'SPECIES', 'family': taxon.get('family', 'Unknown'), 'genus': taxon['genus'], 'status': 'ACCEPTED', 'aliases': [{'name': taxon['canonicalName'], 'kind': 'ACCEPTED_NAME', 'url': f'https://www.gbif.org/species/{accepted}'}], 'licence': 'CC-BY-4.0', 'provenance': tp, 'verified_countries': [], 'scope': 'Scientific-name lookup only; no common-name alias inferred from a chapter heading. Source wording does not establish historical identity.'})
                    if name.casefold() != row['name'].casefold() and not any(a['name'] == name for a in row['aliases']):
                        row['aliases'].append({'name': name, 'kind': 'INPUT_SYNONYM_MATCH', 'url': url})
        decisions.append(decision)
        print(name, decision['status'], flush=True)
    for row in taxa.values():
        url = f"https://api.gbif.org/v1/species/{row['id'].split(':')[1]}/vernacularNames?limit=200"
        common, _ = client.json(url)
        names = sorted({v['vernacularName'] for v in common.get('results', []) if v.get('language') in ('eng', 'en') and len(v.get('vernacularName', '')) >= 4})[:8]
        row['aliases'] += [{'name': n, 'kind': 'VERNACULAR', 'url': url} for n in names]
        row['scope'] = 'GBIF scientific and English vernacular lookup; no chapter heading imported as an alias. Regional common-name collision checks are not available for expanded taxa. Source wording does not establish historical identity.'
    target = DATA / 'taxa_extended.json'
    write_json(target, {'taxa': sorted(taxa.values(), key=lambda t: t['name']), 'observations': decisions, 'scope': 'Exact GBIF scientific-name reconciliation of parenthetical source strings. Not held-out historical identity evaluation; no benchmark labels imported.'})
    write_json(ROOT / 'data/taxonomy_expansion.lock.json', {'created_at': now(), 'file': 'data/demo/taxa_extended.json', 'sha256': digest(target.read_bytes()), 'additional_taxa': len(taxa), 'observed_strings': len(observations), 'source_sha256': digest((DATA / 'fernie_passages.json').read_bytes()), 'licence': 'CC-BY-4.0', 'url': 'https://www.gbif.org/dataset/d7dddbf4-2cf0-4f39-9b2a-bb099caae36c', 'rule': 'Strict exact Plantae species match; accepted record fetched separately; nonexact, nonplant and non-species withheld; scientific aliases only.'})
    print('Additional exact scientific-name taxa:', len(taxa), flush=True)


if __name__ == '__main__':
    main()
