"""Ground all screening quotes in their own stored publication.

Adapted from DSH v2's provenance checks, retaining Global's paper ownership
check. Exact quotation is source integrity, not proof of a scientific claim.
"""
from __future__ import annotations


def grounded_span(paper, span):
    if not isinstance(span, dict):
        raise ValueError('A screening quote must be an object')
    start, end, text = span.get('start'), span.get('end'), span.get('text')
    if type(start) is not int or type(end) is not int or not isinstance(text, str) or not text:
        raise ValueError('A screening quote needs exact text and integer offsets')
    kind = span.get('source_kind')
    if kind in ('FULL_TEXT_METHODS', 'FULL_TEXT_METHODS_TABLE'):
        matches = [c for c in paper.get('methods_contexts', []) if c.get('id') == span.get('source_id')]
        if len(matches) != 1:
            raise ValueError('The quoted Methods source is not unique in this publication')
        context = matches[0]
        if (context.get('source_kind') or 'FULL_TEXT_METHODS') != kind or context.get('paper_id') != paper['id']:
            raise ValueError('The quoted Methods type or publication owner differs')
        source, url, licence = context['text'], context['url'], context.get('licence')
    elif kind in ('PUBLICATION_TITLE', 'PUBLICATION_ABSTRACT', None):
        # Untyped legacy spans were abstract-relative: preserve that priority.
        choices = [('PUBLICATION_ABSTRACT', paper.get('abstract') or ''),
                   ('PUBLICATION_TITLE', paper.get('title') or '')]
        matches = [(k, s) for k, s in choices if (kind is None or kind == k)
                   and 0 <= start < end <= len(s) and s[start:end] == text]
        if not matches:
            raise ValueError('Screening quote/source span mismatch')
        kind, source = matches[0]
        url, licence = paper.get('url'), paper.get('licence')
    else:
        raise ValueError('Unsupported screening quote source type')
    if not 0 <= start < end <= len(source) or source[start:end] != text:
        raise ValueError('Screening quote/source span mismatch')
    if span.get('url') is not None and span['url'] != url:
        raise ValueError('The quote URL differs from its stored source')
    if span.get('licence') is not None and span['licence'] != licence:
        raise ValueError('The quote rights differ from its stored source')
    return {**span, 'source_kind': kind, 'url': url,
            **({'licence': licence} if licence else {})}


def check_spans(check):
    spans = check.get('spans', [])
    if not isinstance(spans, list):
        raise ValueError('Screening quotes must be a list')
    values = list(spans)
    if check.get('span') is not None and check['span'] not in values:
        values.append(check['span'])
    return values


def ground_checks(paper, screening):
    for check in screening['checks']:
        check['spans'] = [grounded_span(paper, s) for s in check_spans(check)]
        if check.get('span') is not None:
            check['span'] = grounded_span(paper, check['span'])
    return screening


def validate_checks(paper, screening):
    for check in screening.get('checks', []):
        for span in check_spans(check):
            grounded_span(paper, span)


def exact_abstract_quote(paper, text, *, start=None, end=None):
    """Prefer supplied source offsets; infer legacy offsets only for a unique quote."""
    if not text:
        return None
    if start is None and end is None:
        abstract = paper.get('abstract') or ''
        start = abstract.find(text)
        if start < 0 or abstract.find(text, start + 1) >= 0:
            return None
        end = start + len(text)
    return grounded_span(paper, {'text': text, 'start': start, 'end': end,
                                 'source_kind': 'PUBLICATION_ABSTRACT'})


def anchor_legacy_outcome(evidence):
    """Add missing offsets to old outcome quotes without recomputing decisions.

    An ambiguous legacy quote is retained as unanchored text, never assigned
    guessed offsets or silently promoted into a checked source quotation.
    """
    for check in (evidence.get('comparability') or {}).get('checks', []):
        span = check.get('span')
        if check.get('check') != 'outcome' or not isinstance(span, dict) or set(span) != {'text'}:
            continue
        finding = evidence.get('relation', {}).get('reported_finding') or {}
        known = finding if finding.get('supporting_text') == span['text'] else {}
        anchored = exact_abstract_quote(evidence['paper'], span['text'], start=known.get('start'), end=known.get('end'))
        if anchored:
            check['span'] = anchored
        else:
            check['legacy_unanchored_text'] = span['text']
            check['quote_status'] = 'LEGACY_AMBIGUOUS_OR_MISSING_SOURCE_OFFSETS'
            check['span'] = None
