"""Researcher-written case conclusions with exact, recheckable references."""
import json
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from src.common import digest, now
from src.graph.store import review_anchors, source_key


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


class CaseDraft(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    question: str = Field(min_length=3, max_length=300)
    finding: Literal['SOURCE_RECORD_ONLY', 'CONDITIONAL_LINKS', 'NOT_ESTABLISHED']
    reason: str = Field(min_length=10, max_length=2000)
    reviewer: str = Field(min_length=1, max_length=80)
    source_claim_ids: list[str] = Field(min_length=1, max_length=12)
    evidence_ids: list[str] = Field(default_factory=list, max_length=12)
    next_steps: str = Field(default='', max_length=1000)

    @model_validator(mode='after')
    def selected(self):
        if len(set(self.source_claim_ids)) != len(self.source_claim_ids) or len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError('Choose each source statement or study once')
        if self.finding == 'CONDITIONAL_LINKS' and not self.evidence_ids:
            raise ValueError('A conditional literature conclusion needs a selected study; use a source-only or not-established finding otherwise')
        return self


class SourceReference(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    anchor_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    text: str = Field(min_length=1, max_length=50000)
    start: int = Field(ge=0, le=49999)
    end: int = Field(gt=0, le=50000)

    @model_validator(mode='after')
    def span(self):
        if self.end - self.start != len(self.text):
            raise ValueError('Invalid source quotation span')
        return self


class StudyReference(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    anchor_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    paper_id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=2000)
    url: str | None = Field(default=None, max_length=2048)
    doi: str | None = Field(default=None, max_length=300)
    taxon_id: str = Field(min_length=1, max_length=200)
    condition_id: str = Field(min_length=1, max_length=200)
    year: int | None = Field(default=None, ge=1000, le=3000)
    licence: str | None = Field(default=None, max_length=500)

    @field_validator('url')
    @classmethod
    def safe_url(cls, value):
        if value is not None:
            parts = urlsplit(value)
            if parts.scheme not in ('http', 'https') or not parts.netloc or any(ord(c) < 32 for c in value):
                raise ValueError('Study references require an http/https source URL')
        return value


class CaseNote(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    kind: Literal['RESEARCHER_SYNTHESIS_NOT_SOURCE_OR_MODEL_OUTPUT'] = 'RESEARCHER_SYNTHESIS_NOT_SOURCE_OR_MODEL_OUTPUT'
    source_key: str = Field(pattern=r'^[0-9a-f]{64}$')
    question: str = Field(min_length=3, max_length=300)
    finding: Literal['SOURCE_RECORD_ONLY', 'CONDITIONAL_LINKS', 'NOT_ESTABLISHED']
    reason: str = Field(min_length=10, max_length=2000)
    reviewer: str = Field(min_length=1, max_length=80)
    next_steps: str = Field(default='', max_length=1000)
    source_citations: list[SourceReference] = Field(min_length=1, max_length=12)
    evidence_citations: list[StudyReference] = Field(default_factory=list, max_length=12)
    origin_run_id: str = Field(pattern=r'^[0-9a-f]{24}$')
    created_at: str = Field(max_length=50)
    authorship: Literal['DECLARED_LOCALLY_NOT_AUTHENTICATED', 'CLAIMED_BY_IMPORTED_FILE_NOT_AUTHENTICATED'] = 'DECLARED_LOCALLY_NOT_AUTHENTICATED'

    @field_validator('created_at')
    @classmethod
    def dated(cls, value):
        if datetime.fromisoformat(value.replace('Z', '+00:00')).tzinfo is None:
            raise ValueError('A conclusion timestamp must include its timezone')
        return value

    @model_validator(mode='after')
    def unique(self):
        for refs in (self.source_citations, self.evidence_citations):
            keys = [r.anchor_sha256 for r in refs]
            if len(set(keys)) != len(keys):
                raise ValueError('Duplicate conclusion references')
        if self.finding == 'CONDITIONAL_LINKS' and not self.evidence_citations:
            raise ValueError('A conditional literature conclusion needs a study reference')
        return self


def choices(result):
    key = source_key(result)
    sources = []
    for claim in result.get('historical_claims', []):
        span = claim['support']
        policy = {k: claim.get(k) for k in ('statement_role', 'relation_scope', 'negated')}
        policy['topics'] = [{k: c.get(k) for k in ('id', 'original', 'start', 'end', 'source_assertion')} for c in claim.get('conditions', [])]
        sources.append({'target_id': claim['id'], 'anchor_sha256': digest(canonical([key, span, policy])), **{k: span[k] for k in ('text', 'start', 'end')}})
    if not sources:
        span = {'text': result['input'], 'start': 0, 'end': len(result['input'])}
        sources.append({'target_id': 'source:whole-input', 'anchor_sha256': digest(canonical([key, 'UNEXTRACTED_WHOLE_SOURCE', span])), **span})
    anchors = review_anchors(result)
    studies = []
    for row in result.get('evidence', []):
        paper = row['paper']
        stated_year = str(paper.get('year') or '')[:4]
        year = int(stated_year) if stated_year.isdigit() and 1000 <= int(stated_year) <= 3000 else None
        studies.append({'target_id': row['id'], 'anchor_sha256': digest(canonical(anchors[('evidence', row['id'])])),
                        'paper_id': paper['id'], 'title': paper['title'], 'url': paper.get('url'), 'doi': paper.get('doi'),
                        'taxon_id': row['taxon_id'], 'condition_id': row['condition_id'], 'year': year, 'licence': paper.get('licence')})
    return {'source_citations': sources, 'evidence_citations': studies}


def portable(value):
    return CaseNote.model_validate({k: value[k] for k in CaseNote.model_fields if k in value}).model_dump()


def build_note(draft, result):
    draft = CaseDraft.model_validate(draft)
    options = choices(result)
    picked = {}
    for field, ids in [('source_citations', draft.source_claim_ids), ('evidence_citations', draft.evidence_ids)]:
        available = {r['target_id']: r for r in options[field]}
        if any(id not in available for id in ids):
            raise ValueError('A selected source statement or study is not part of this analysis')
        picked[field] = [{k: v for k, v in available[id].items() if k != 'target_id'} for id in ids]
    value = {k: getattr(draft, k) for k in ('question', 'finding', 'reason', 'reviewer', 'next_steps')}
    return CaseNote(**value, **picked, source_key=source_key(result), origin_run_id=result['run_id'], created_at=now()).model_dump()


def resolve_note(value, result):
    note = portable(value)
    options = choices(result)
    matched, missing = {}, {}
    same_source = note['source_key'] == source_key(result)
    for field in ('source_citations', 'evidence_citations'):
        available = {r['anchor_sha256']: r for r in options[field]}
        matched[field], missing[field] = [], []
        for ref in note[field]:
            choice = available.get(ref['anchor_sha256'])
            if same_source and choice and ref == {k: v for k, v in choice.items() if k != 'target_id'}:
                matched[field].append(choice['target_id'])
            else:
                missing[field].append(ref['anchor_sha256'])
    warnings = []
    claims = [c for c in result.get('historical_claims', []) if c['id'] in matched['source_citations']]
    limit_labels = {'NEGATED_USE': 'denied in the source', 'QUESTION_NOT_ATTESTATION': 'a question, not a recorded use',
                    'NOT_ESTABLISHED': 'not established by the source', 'NO_BENEFIT_WORDING_NOT_USE_ATTESTATION': 'no-benefit wording, not an attested use',
                    'NEGATED_ADVERSE_EFFECT_NOT_USE': 'denied adverse effect, not a use'}
    limits = list(dict.fromkeys(t['original'] + ' — ' + limit_labels[t['source_assertion']] for c in claims for t in c.get('conditions', []) if t.get('source_assertion') in limit_labels))
    if limits:
        warnings.append('Selected source limits: ' + '; '.join(limits[:12]) + '. These are not affirmed-use statements.')
    if not claims and same_source:
        warnings.append('No use statement was extracted from the selected material. Read the original source manually; this is not proof that no use exists.')
    if any(t.get('source_effect_wording') for c in claims for t in c.get('conditions', [])):
        warnings.append('The selected sentence contains no-benefit wording. Inspect its subject and outcome; a record of use is not a report of benefit.')
    if any(c.get('relation_scope') in ('MULTI_PLANT_CLAUSE_UNCERTAIN_RELATION', 'PARAGRAPH_CONTEXT_UNCERTAIN_RELATION') for c in claims):
        warnings.append('The selected source includes an unresolved plant attribution. Keep the identity assumptions explicit.')
    if note['finding'] == 'CONDITIONAL_LINKS' and not any(c.get('statement_role') == 'THERAPEUTIC_USE_RECORDED' and any(t.get('source_assertion', 'AFFIRMED_USE_WORDING') == 'AFFIRMED_USE_WORDING' for t in c.get('conditions', [])) for c in claims):
        warnings.append('The selected source does not affirm a use. The conclusion needs manual review; study references cannot turn this wording into an attested use.')
    selected_studies = [r for r in result.get('evidence', []) if r['id'] in matched['evidence_citations']]
    selected_spans = {(c['support']['start'], c['support']['end']) for c in claims}
    if any(not selected_spans.intersection(((c.get('support') or {}).get('start'), (c.get('support') or {}).get('end')) for c in r.get('historical_contexts', [])) for r in selected_studies):
        warnings.append('At least one study was linked to a different source statement in this analysis. Explain its relevance instead of assuming that its citation supports the selected quote.')
    if any(not r['paper'].get('abstract') for r in selected_studies):
        warnings.append('At least one selected study has citation metadata only; read its original report before drawing a conclusion.')
    if any(r['relation']['relation'] in ('IRRELEVANT', 'INSUFFICIENT') for r in selected_studies):
        warnings.append('At least one selected study has insufficient or irrelevant automated evidence. These citations do not establish the conclusion.')
    return {**note, 'reference_status': 'CURRENT_REFERENCES' if same_source and not any(missing.values()) else 'NEEDS_RECHECK',
            'source_claim_ids': matched['source_citations'], 'evidence_ids': matched['evidence_citations'],
            'unmatched_source_references': missing['source_citations'], 'unmatched_study_references': missing['evidence_citations'],
            'reference_warnings': warnings,
            'scope': 'Researcher-written interpretation, not an AI answer or authenticated expert review. Matching references establishes record continuity, not historical identity, efficacy or correctness.'}
