"""Record GNverifier on scientific-name inputs and compare database agreement.

These inputs are Fernie's author-written Latin names, not his vernacular headings.
The frozen GBIF modernisation is a reference database assertion, not ground truth.
"""
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, digest, now
from src.ingestion.tls import tls_context
from src.taxonomy import Resolver
from src.nlp.extract import normalize


def main():
    refs = read_json(ROOT / 'benchmark/historical_transfer/fernie_reference.json')['records']
    names = sorted({r['author_name'] for r in refs})
    cache = ROOT / '.cache/gnverifier-scientific.json'
    payload = {'nameStrings': names}
    if cache.exists():
        raw = read_json(cache)
        if raw['queries'] != names:
            raise ValueError('Existing external-service cache uses different queries')
    else:
        req = Request('https://verifier.globalnames.org/api/v1/verifications', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'FoliaTrace noncommercial benchmark'})
        with urlopen(req, context=tls_context(), timeout=45) as r:
            body = r.read(2_000_000).decode()
        raw = {'retrieved_at': now(), 'queries': names, 'response': json.loads(body), 'sha256': digest(body)}
        write_json(cache, raw)
    responses = {r['name']: r for r in raw['response']['names']}
    resolver = Resolver(read_json(DATA / 'taxa.json'))
    records = []
    for r in refs:
        external = responses.get(r['author_name'], {})
        best = external.get('bestResult') or {}
        local = resolver.resolve(r['author_name'])
        canonical = best.get('currentCanonicalSimple') or best.get('matchedCanonicalSimple')
        expected = normalize(r['reference_name'] or '')
        # Name equality is reported as agreement; differences need review, not a
        # declaration that the multi-source verifier or GBIF must be wrong.
        agrees = normalize(canonical or '') == expected
        local_agrees = any(normalize(c['name'] if r['reference_rank'] == 'SPECIES' else c['name'].split()[0]) == expected for c in local['candidates'])
        records.append({'id': r['id'], 'scientific_query': r['author_name'], 'reference_name': r['reference_name'], 'reference_rank': r['reference_rank'], 'local_candidates': [c['name'] for c in local['candidates']], 'local_agrees_with_gbif_reference': local_agrees, 'gnverifier': {'canonical': canonical, 'match_type': external.get('matchType'), 'data_source': best.get('dataSourceTitleShort'), 'record_id': best.get('recordId'), 'outlink': best.get('outlink')}, 'gnverifier_agrees_with_gbif_reference': agrees})
    report = {'created_at': now(), 'service_retrieved_at': raw['retrieved_at'], 'endpoint': 'https://verifier.globalnames.org/api/v1/verifications', 'response_sha256': raw['sha256'], 'task': 'Scientific-name reconciliation, distinct from the original vernacular-heading transfer task.', 'reference_tier': 'SOURCE_ASSERTED_NAME_PLUS_GBIF_DATABASE_MODERNISATION', 'n_records': len(records), 'unique_queries': len(names), 'local_snapshot_taxa': 24, 'summary': {'local_answered': sum(bool(r['local_candidates']) for r in records), 'local_reference_agreement': sum(r['local_agrees_with_gbif_reference'] for r in records), 'gnverifier_answered': sum(bool(r['gnverifier']['canonical']) for r in records), 'gnverifier_reference_agreement': sum(r['gnverifier_agrees_with_gbif_reference'] for r in records)}, 'scope': 'Coverage and agreement, not historical identity accuracy. Default GNverifier multi-source best result, not limited to GBIF or the 24-taxon snapshot. A fair scientific-name input does not justify superiority claims on vernacular names. No upstream narrative or full database copied; selected factual names/IDs/outlinks only.', 'records': records}
    write_json(ROOT / 'reports/name_service_comparison.json', report)
    print(report['summary'])


if __name__ == '__main__':
    main()
