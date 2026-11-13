"""PubMed literature for every candidate taxon, human studies first.

Bibliographic records go into the repository. Abstracts stay in the git-ignored local cache:
PubMed abstracts keep their publishers' rights, so this script rebuilds them on each machine.
"""
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, digest, now
from src.ingestion.client import ScientificClient
from src.ingestion.pubmed import ESEARCH, tiers, name_clause, parse_articles, fetch_records


def main():
    client = ScientificClient(interval=0.36)
    core = read_json(DATA / 'taxa_core.json')['taxa']
    base = read_json(DATA / 'taxa.json') + read_json(DATA / 'taxa_extended.json')['taxa']
    by_id = {t['id']: t for t in base}
    by_id.update({t['id']: t for t in core})
    existing = {str(p['pmid']): p['id'] for p in read_json(DATA / 'papers.json') + read_json(DATA / 'papers_extended.json')['papers'] if p.get('pmid')}
    wanted, searches = defaultdict(set), []
    taxa = sorted(by_id.values(), key=lambda t: t['name'])
    for index, taxon in enumerate(taxa):
        names = name_clause(taxon)
        row = {'taxon_id': taxon['id'], 'clause': names, 'tiers': {}}
        for tier, suffix, limit in tiers():
            url = ESEARCH + '?' + urlencode({'db': 'pubmed', 'term': f'({names}){suffix}', 'retmode': 'json', 'retmax': limit, 'sort': 'relevance'})
            body, _ = client.json(url)
            found = body.get('esearchresult', {})
            if 'idlist' not in found:
                print('search failed', taxon['name'], tier, str(body)[:120], flush=True)
            ids = found.get('idlist', [])
            row['tiers'][tier] = {'count': int(found.get('count', 0)), 'ids': ids}
            for pmid in ids:
                wanted[pmid].add(taxon['id'])
        searches.append(row)
        if index % 25 == 0:
            print(index, taxon['name'], len(wanted), flush=True)
    print('unique PubMed records', len(wanted), flush=True)
    pending = [pmid for pmid in wanted if pmid not in existing]
    records, abstracts = {}, {}
    for start in range(0, len(pending), 150):
        for article in fetch_records(client, pending[start:start + 150]):
            pmid = article.pop('pmid_key')
            abstracts[pmid] = article.pop('abstract')
            records[pmid] = {**article, 'taxon_ids': sorted(wanted[pmid])}
        print('fetched', start, flush=True)
    target = DATA / 'papers_pubmed.json'
    write_json(target, {'papers': sorted(records.values(), key=lambda p: p['id']), 'searches': searches, 'scope': 'PubMed bibliographic records for candidate taxa, ranked by PubMed relevance within human-study, review and preclinical tiers. Not a systematic review; abstracts are not redistributed.'})
    local = ROOT / '.cache/literature'
    local.mkdir(parents=True, exist_ok=True)
    write_json(local / 'pubmed_abstracts.json', abstracts)
    write_json(ROOT / 'data/pubmed.lock.json', {'created_at': now(), 'file': 'data/demo/papers_pubmed.json', 'sha256': digest(target.read_bytes()), 'records': len(records), 'taxa_searched': len(taxa), 'rights': 'Bibliographic metadata only in the repository; abstracts remain in .cache/literature on the local machine.', 'url': ESEARCH})
    print('Records', len(records), 'with abstract', sum(bool(v) for v in abstracts.values()), flush=True)


if __name__ == '__main__':
    main()
