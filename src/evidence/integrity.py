"""Publication exclusion policy shared by search and saved-reading views."""
from src.common import digest


def publication_excluded(paper, withdrawn=()):
    identifiers = {paper.get(key) for key in ('id', 'source_id', 'pmid', 'pmcid', 'doi')}
    if paper.get('pmid'):
        identifiers.add('PMID' + str(paper['pmid']))
    return bool(paper.get('retracted') or (identifiers - {None, ''}) & set(withdrawn))


def publication_status(papers, withdrawn=()):
    excluded = sorted(p['id'] for p in papers if publication_excluded(p, withdrawn))
    return {'excluded_ids': excluded,
            'policy_sha256': digest(repr((sorted(withdrawn), excluded))),
            'scope': 'Stored retraction flags and current local withdrawal list; not a live global retraction service.'}
