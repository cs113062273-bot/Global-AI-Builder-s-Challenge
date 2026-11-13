"""Portable researcher decisions; imported scientific output is never trusted or executed."""
import json
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from src.common import digest, now
from src.graph.store import GraphStore, review_anchors
from src.evidence.casework import CaseNote, portable, resolve_note

MAX_HANDOFF_BYTES = 2_000_000


class HandoffCapacityError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


class Decision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    target_kind: Literal['identity', 'evidence']
    target_id: str = Field(min_length=1, max_length=200)
    anchor_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    decision: Literal['ACCEPT', 'REJECT', 'INSUFFICIENT_INFORMATION']
    reason: str = Field(min_length=3, max_length=1000)
    reviewer: str = Field(min_length=1, max_length=80)
    created_at: str = Field(max_length=50)
    origin_run_id: str = Field(pattern=r'^[0-9a-f]{24}$')

    @field_validator('created_at')
    @classmethod
    def dated(cls, value):
        if datetime.fromisoformat(value.replace('Z', '+00:00')).tzinfo is None:
            raise ValueError('A decision timestamp must include its timezone')
        return value


class Payload(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    input: str = Field(min_length=1, max_length=50000)
    source: dict
    original_run_id: str = Field(pattern=r'^[0-9a-f]{24}$')
    original_snapshot: str = Field(pattern=r'^[0-9a-f]{64}$')
    original_code: str = Field(max_length=100)
    created_at: str = Field(max_length=50)
    name_to_inspect: str | None = Field(default=None, min_length=2, max_length=120)
    decisions: list[Decision] = Field(max_length=1000)
    carried_notes: list[Decision] = Field(default_factory=list, max_length=1000)
    case_notes: list[CaseNote] = Field(default_factory=list, max_length=20)
    active_case_note_sha256: str | None = Field(default=None, pattern=r'^[0-9a-f]{64}$')


class Packet(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    format: Literal['FOLIATRACE_RESEARCH_HANDOFF_V1', 'FOLIATRACE_RESEARCH_HANDOFF_V2']
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    payload: Payload


def export_packet(result, receipts=()):
    anchors = review_anchors(result)
    decisions = []
    for review in result.get('researcher_reviews', []):
        target = (review['target_kind'], review['target_id'])
        if target in anchors:
            decisions.append({**{k: review[k] for k in ('target_kind', 'target_id', 'decision', 'reason', 'reviewer', 'created_at')},
                              'anchor_sha256': digest(canonical(anchors[target])),
                              'origin_run_id': review.get('origin_run_id', result['run_id'])})
    notes = {}
    case_notes = {}
    active_case_note = None
    if result.get('case_note'):
        note = portable(result['case_note'])
        active_case_note = digest(canonical(note))
        case_notes[active_case_note] = note
    for receipt in receipts:
        for row in receipt.get('unmatched', []) + receipt.get('conflicts', []):
            row = Decision.model_validate(row).model_dump()
            notes[digest(canonical(row))] = row
        for row in receipt.get('case_notes', {}).get('unmatched', []) + receipt.get('case_notes', {}).get('conflicts', []) + receipt.get('case_notes', {}).get('carried', []):
            note = portable(row)
            case_notes[digest(canonical(note))] = note
    payload = {'input': result['input'], 'source': result['source'], 'original_run_id': result['run_id'],
               'original_snapshot': result['snapshot_sha256'], 'original_code': result['code_fingerprint'],
               'created_at': now(), 'name_to_inspect': result.get('configuration', {}).get('requested_name'),
               'decisions': decisions, 'carried_notes': list(notes.values())}
    version = 'FOLIATRACE_RESEARCH_HANDOFF_V1'
    if len(decisions) > 1000 or len(notes) > 1000 or len(case_notes) > 20:
        raise HandoffCapacityError('Too many retained notes for one portable handoff')
    if case_notes:
        version = 'FOLIATRACE_RESEARCH_HANDOFF_V2'
        payload['case_notes'] = list(case_notes.values())
        payload['active_case_note_sha256'] = active_case_note
    packet = {'format': version, 'sha256': digest(canonical(payload)), 'payload': payload}
    Packet.model_validate(packet)
    return packet


def prepare_restore(raw, current_pipeline):
    packet = Packet.model_validate(raw)
    # Optional V2 fields must not alter the checksum of a legacy V1 payload.
    payload = packet.payload.model_dump(exclude_unset=True)
    if digest(canonical(payload)) != packet.sha256:
        raise ValueError('Handoff checksum differs. No research data was changed.')
    if packet.format == 'FOLIATRACE_RESEARCH_HANDOFF_V1' and payload.get('case_notes'):
        raise ValueError('Research conclusions require a V2 handoff')
    if payload.get('case_notes'):
        if 'active_case_note_sha256' not in payload:
            raise ValueError('A V2 handoff must identify the active conclusion or explicitly retain notes only')
        hashes = [digest(canonical(note)) for note in payload['case_notes']]
        if len(hashes) != len(set(hashes)):
            raise ValueError('Duplicate conclusion notes in handoff')
        if payload['active_case_note_sha256'] is not None and payload['active_case_note_sha256'] not in hashes:
            raise ValueError('The active conclusion is not present in this handoff')
    decisions = payload['decisions'] + payload.get('carried_notes', [])
    anchors = [r['anchor_sha256'] for r in payload['decisions']]
    if len(anchors) != len(set(anchors)):
        raise ValueError('Duplicate decision targets in handoff')
    source = payload['source']
    known = next((p for p in current_pipeline.passages + current_pipeline.extra_passages if p['id'] == source.get('id')), None)
    if known:
        expected = {k: v for k, v in known.items() if k != 'text'}
        if source != expected or payload['input'] != known['title'] + '\n\n' + known['text']:
            raise ValueError('Bundled source differs from the active source. Restore was refused.')
    elif (set(source) != {'id', 'title', 'url', 'licence', 'context', 'community'} or
          source.get('id') != 'user-provided' or source.get('licence') != 'USER_RIGHTS_UNVERIFIED' or
          source.get('url') is not None or source.get('community') is not None or
          not isinstance(source.get('title'), str) or not 1 <= len(source['title']) <= 200 or
          not isinstance(source.get('context'), str) or len(source['context']) > 1000):
        raise ValueError('Only an unchanged bundled source or bounded researcher-provided text can be restored')
    if source['id'] in current_pipeline.withdrawn() or source.get('source_id') in current_pipeline.withdrawn():
        raise ValueError('The source is withdrawn; restore was refused')
    # An independent pipeline avoids changing shared network/cache mode during concurrent requests.
    # A temporary store receives no persisted analysis; the real store changes only after validation.
    from src.pipeline import Pipeline
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory(prefix='foliatrace-handoff-') as tmp:
        p = Pipeline(store=GraphStore(Path(tmp) / 'preview.sqlite'))
        p.client.offline = True
        active_note = next((note for note in payload.get('case_notes', []) if digest(canonical(note)) == payload.get('active_case_note_sha256')), None)
        local_note = current_pipeline.store.case_note_record({'source': source, 'input': payload['input']})
        retained = [{k: reference[k] for k in ('taxon_id', 'condition_id', 'paper_id')} for note in (local_note, active_note) if note for reference in note.get('evidence_citations', [])]
        result = p.analyze(payload['input'], source=source, method='bm25', persist=False,
                           name_to_inspect=payload.get('name_to_inspect'), retained_references=retained)
    from src.api.contracts import AnalysisRecord
    AnalysisRecord.model_validate(result)
    targets = {digest(canonical(anchor)): target for target, anchor in review_anchors(result).items()}
    matched, unmatched = {}, []
    for review in decisions:
        target = targets.get(review['anchor_sha256'])
        if target is None:
            unmatched.append(review)
        elif target not in matched:
            matched[target] = {**review, 'target_kind': target[0], 'target_id': target[1]}
        elif any(matched[target][k] != review[k] for k in ('decision', 'reason', 'reviewer', 'created_at')):
            unmatched.append(review)
    receipt = {'packet_sha256': packet.sha256, 'original_run_id': payload['original_run_id'],
               'restored_at': now(), 'run_id': result['run_id'], 'unmatched': unmatched,
               'conflicts': [], 'imported': [],
               'scope': 'Reanalysed offline using current local data and BM25. Decisions are matched by exact source and research target. File authorship and scientific correctness are not authenticated.'}
    if payload.get('case_notes'):
        receipt['case_notes'] = {'ready': [], 'imported': [], 'unmatched': [], 'conflicts': [], 'carried': []}
        for value in payload['case_notes']:
            active = digest(canonical(value)) == payload['active_case_note_sha256']
            note = {**portable(value), 'authorship': 'CLAIMED_BY_IMPORTED_FILE_NOT_AUTHENTICATED'}
            resolved = resolve_note(note, result)
            group = ('ready' if active else 'carried') if resolved['reference_status'] == 'CURRENT_REFERENCES' else 'unmatched'
            receipt['case_notes'][group].append(note)
    return result, list(matched.values()), receipt
