"""Compare keyword and neural reading queues without inferring an answer.

The same bounded, species-name-scoped pool feeds both rankers. Name occurrence
is a search constraint, never a historical identification or study eligibility
decision. This search deliberately does not use the source's lexical use-topic
filter: the reader can ask a different question in ordinary language.
"""
from __future__ import annotations

import math
import time

from src.common import ROOT, digest
from src.evidence.integrity import publication_status

VERSION = 'identity-question-search-v3'
POOL_LIMIT = 60


def rank_scope(index, scores, positions, query, limit, identity_scope, cap=POOL_LIMIT, named_candidates=None):
    available = [i for i in positions if index.papers[i].get('abstract', '').strip()]
    pool = sorted(available, key=lambda i: (-float(scores[i]), index.papers[i]['id']))[:cap]
    documents = [index.papers[i]['title'] + ' ' + index.papers[i]['abstract'] for i in pool]
    content_hash = digest('\n'.join(index.papers[i]['id'] + '\n' + text for i, text in zip(pool, documents)))
    neural, neural_scores, failure = [], {}, None
    if pool:
        try:
            values = index.reranker.score(query, documents)
            if len(values) != len(pool) or not all(math.isfinite(float(v)) for v in values):
                raise ValueError('Invalid neural ranking output')
            neural_scores = dict(zip(pool, map(float, values)))
            neural = sorted(pool, key=lambda i: (-neural_scores[i], index.papers[i]['id']))
        except Exception as error:
            # Inference is a failure boundary (including native ONNX errors).
            # Preserve the keyword pool, and report failure rather than silently
            # returning a model-free ranking labelled as AI.
            failure = type(error).__name__
    ranks = {i: n + 1 for n, i in enumerate(pool)}

    def card(i):
        p = index.papers[i]
        abstract = p['abstract']
        return {'id': p['id'], 'title': p['title'], 'year': p.get('year'),
                'url': p.get('url'), 'doi': p.get('doi'), 'licence': p.get('licence'),
                'publication_types': p.get('publication_types', []),
                'abstract': abstract, 'abstract_sha256': digest(abstract),
                'keyword_rank': ranks[i], 'keyword_score': round(float(scores[i]), 5),
                'ai_score': round(neural_scores[i], 5) if i in neural_scores else None,
                'identity_scope': identity_scope,
                'named_candidates': (named_candidates or {}).get(i, []),
                'review_status': 'UNREVIEWED_READING_CANDIDATE'}

    keyword_ids = [index.papers[i]['id'] for i in pool]
    ai_ids = [index.papers[i]['id'] for i in neural]
    return {'available_abstracts': len(available), 'pool_size': len(pool),
            'pool_truncated': len(available) > cap, 'pool_limit': cap,
            'pool_sha256': content_hash, 'pool_ids': keyword_ids,
            'ai_ranked_ids': ai_ids,
            'ai_status': 'NO_ABSTRACTS' if not pool else 'UNAVAILABLE' if failure else 'RANKED',
            'ai_error_type': failure,
            'low_relevance_warning': bool(neural and neural_scores[neural[0]] < -3),
            'keyword': [card(i) for i in pool[:limit]],
            'ai': [card(i) for i in neural[:limit]],
            'top_k_overlap': len(set(keyword_ids[:limit]) & set(ai_ids[:limit])) if neural else None}


def compare_question(index, taxa, question, *, limit=5, withdrawn=(), pool_limit=POOL_LIMIT):
    question = question.strip()
    if not 5 <= len(question) <= 500:
        raise ValueError('Enter a research question of 5–500 characters')
    if not 1 <= len(taxa) <= 2 or len({t['id'] for t in taxa}) != len(taxa):
        raise ValueError('Choose one or two different candidate plants')
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError('Choose 1–10 reading candidates')
    started = time.monotonic()
    branches = []
    # Index additions cannot change a pool halfway through this comparison.
    with index.lock:
        status = publication_status(index.papers, withdrawn)
        excluded = set(status['excluded_ids'])
        named_candidates = {}
        for candidate in taxa:
            for i, kind in index.documents_naming(candidate).items():
                if kind == 'SCIENTIFIC_NAME' and index.papers[i]['id'] not in excluded:
                    named_candidates.setdefault(i, []).append({'id': candidate['id'], 'name': candidate['name']})
        for taxon in taxa:
            query = taxon['name'] + ': ' + question
            scores = index.bm25(query)
            named = {i: kind for i, kind in index.documents_naming(taxon).items()
                     if index.papers[i]['id'] not in excluded}
            exact = [i for i, kind in named.items() if kind == 'SCIENTIFIC_NAME']
            available = [i for i in exact if index.papers[i].get('abstract', '').strip()]
            ranked = rank_scope(index, scores, available, query, limit, 'SCIENTIFIC_NAME_MENTION_NOT_STUDY_ELIGIBILITY', cap=pool_limit, named_candidates=named_candidates)
            uncertain = [i for i, kind in named.items() if kind != 'SCIENTIFIC_NAME']
            # Common-name-only studies can be useful leads. Keep them visible in
            # a separate queue; they cannot establish this species' evidence.
            unconfirmed = rank_scope(index, scores, uncertain, query, limit,
                                     'COMMON_NAME_ONLY_IDENTITY_UNCONFIRMED', cap=20, named_candidates=named_candidates)
            branches.append({'taxon_id': taxon['id'], 'name': taxon['name'],
                             'query': query, 'scientific_name_records': len(exact),
                             'missing_abstract_records': len(exact) - len(available),
                             'common_name_only_records_excluded': sum(k != 'SCIENTIFIC_NAME' for k in named.values()),
                             **ranked, 'unconfirmed_name_leads': unconfirmed})
    model_lock = ROOT / 'data/reranker.lock.json'
    shared = sorted(set(branches[0]['pool_ids']) & set(branches[1]['pool_ids'])) if len(branches) == 2 else []
    return {'version': VERSION, 'question': question, 'branches': branches,
            'publication_status': status,
            'shared_pool_ids': shared, 'pool_limit_per_branch': POOL_LIMIT,
            'model': 'cross-encoder/ms-marco-MiniLM-L6-v2',
            'model_manifest_sha256': digest(model_lock.read_bytes()) if model_lock.exists() else None,
            'elapsed_seconds': round(time.monotonic() - started, 3),
            'scope': 'Same pool for both rankers; at most 60 keyword-selected local abstracts per plant. '
                     'Up to 20 additional common-name-only abstracts are ranked separately as identity-unconfirmed leads. '
                     'AI scores are relevance logits, not confidence, efficacy, or an answer. '
                     'Name mentions can occur in background, mixtures, comparisons, or exclusions. '
                     'Stored retraction flags and the local withdrawal list are excluded before either reading queue is built; this is not a live retraction database. '
                     'Read the abstract and confirm the actual species, preparation, population, and result. '
                     'No topic filter, relevance cutoff, full-text coverage, systematic search, or clinical conclusion is claimed.'}
