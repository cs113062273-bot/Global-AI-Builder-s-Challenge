"""PubMed human studies for every plant and topic the books actually pair.

The species-level snapshot keeps the 24 most relevant human records per plant, so a topic of a
much-studied plant can miss its trials. This adds a focused search per pair in the research map.
"""
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, digest, now
from src.graph.store import GraphStore
from src.ingestion.client import ScientificClient
from src.ingestion.pubmed import ESEARCH, HUMAN, name_clause, fetch_records
from src.nlp.extract import research_terms
from src.pipeline import Pipeline

PER_PAIR = 12


def main():
    with tempfile.TemporaryDirectory(prefix='foliatrace-topics-') as tmp:
        pipeline = Pipeline(store=GraphStore(Path(tmp) / 'a.sqlite'))
        client = ScientificClient(interval=0.36)
        pairs = sorted({(r['taxon_id'], r['condition_id']) for r in read_json(ROOT / 'reports/evidence_map.json')['rows']})
        present = {str(p['pmid']) for p in pipeline.papers if p.get('pmid')}
        wanted = {}
        for index, (taxon_id, condition_id) in enumerate(pairs):
            taxon = pipeline.taxmap.get(taxon_id)
            if not taxon:
                continue
            topic = ' OR '.join(f'"{t}"[tiab]' for t in research_terms(condition_id))
            url = ESEARCH + '?' + urlencode({'db': 'pubmed', 'term': f'({name_clause(taxon)}) AND ({topic}){HUMAN}', 'retmode': 'json', 'retmax': PER_PAIR, 'sort': 'relevance'})
            body, _ = client.json(url)
            for pmid in body.get('esearchresult', {}).get('idlist', []):
                wanted.setdefault(pmid, set()).add(taxon_id)
            if index % 100 == 0:
                print(index, len(pairs), len(wanted), flush=True)
        target = DATA / 'papers_pubmed.json'
        snapshot = read_json(target)
        local = ROOT / '.cache/literature/pubmed_abstracts.json'
        abstracts = read_json(local) if local.exists() else {}
        pending = [pmid for pmid in wanted if pmid not in present]
        added = []
        for start in range(0, len(pending), 150):
            for article in fetch_records(client, pending[start:start + 150]):
                pmid = article.pop('pmid_key')
                abstracts[pmid] = article.pop('abstract')
                added.append({**article, 'taxon_ids': sorted(wanted[pmid])})
        snapshot['papers'] = sorted(snapshot['papers'] + added, key=lambda p: p['id'])
        snapshot['topic_searches'] = {'pairs': len(pairs), 'per_pair': PER_PAIR, 'added': len(added)}
        write_json(target, snapshot)
        write_json(local, abstracts)
        lock = read_json(ROOT / 'data/pubmed.lock.json')
        write_json(ROOT / 'data/pubmed.lock.json', {**lock, 'created_at': now(), 'sha256': digest(target.read_bytes()), 'records': len(snapshot['papers']), 'topic_pairs_searched': len(pairs)})
        print('Added', len(added), 'records from', len(pairs), 'plant-topic searches', flush=True)


if __name__ == '__main__':
    main()
