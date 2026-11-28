from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path
from threading import Lock
from functools import lru_cache
from collections import Counter
from typing import Literal
from urllib.parse import urlencode
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool

from src import __version__
from src.common import DATA, ROOT, read_json, write_json, digest
from src.nlp.corpus import mine_corpus
from src.pipeline import Pipeline
from src.ingestion.client import ScientificClient
from src.ingestion.pubmed import fetch_records
from src.api.contracts import AnalysisRecord
from src.evidence.classify import conflict_groups
from src.evidence.comparability import not_assessed, summarize
from src.evidence.counterfactual import counterfactuals
from src.evidence.brief import research_brief, brief_markdown
from src.evidence.readings import active_reading_sets
from src.evidence.chemistry import assay_leads
from src.evidence.outcome_model import OutcomeModel
from src.evidence.handoff import export_packet, prepare_restore, MAX_HANDOFF_BYTES, HandoffCapacityError
from src.evidence.casework import CaseDraft, build_note, choices as case_choices
from src.graph.store import source_key
from src.retrieval.knowledge import KnowledgeIndex
from src.nlp.extract import normalize
from src.nlp.reader import propose as reader_propose, status as reader_status
from src.evidence.question_search import compare_question
from src.evidence.question_provenance import anchor_legacy_outcome
from src.evidence.integrity import publication_status, publication_excluded
from src.agent import trace as trace_agent
import httpx

app = FastAPI(title="FoliaTrace research API", version=__version__, description="Research use only. Historical attestation and modern evidence are distinct; no medical advice.")


def _warm_reader():
    # A GPU build compiles its kernels on the first request (about 20 s); do it before the first claim.
    import threading, time as _time, httpx as _httpx
    from src.nlp import reader as _reader

    def run():
        for _ in range(60):
            if _reader.status().get('available'):
                try:
                    _httpx.post(_reader.endpoint() + '/v1/chat/completions', json={'model': _reader.status()['model'], 'max_tokens': 1,
                                'messages': [{'role': 'user', 'content': 'Hi'}]}, timeout=120, trust_env=False)
                except _httpx.HTTPError:
                    pass
                return
            _time.sleep(2)
    threading.Thread(target=run, daemon=True).start()


if not os.environ.get('LOCAL_MODEL_PROVIDER'):
    _warm_reader()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
_corpus_lock = Lock()


@lru_cache(maxsize=1)
def pipeline():
    return Pipeline()


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    return response


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str | None = Field(None, min_length=1, max_length=50000)
    passage_id: str | None = Field(None, max_length=100)
    source_title: str = Field("Researcher-provided text", max_length=200)
    retrieval: Literal["bm25", "embedding", "hybrid", "rerank"] = "bm25"
    name_to_inspect: str | None = Field(None, min_length=2, max_length=120)


@app.get('/api/reader/status')
def reading_model_status():
    return reader_status()


class ReaderRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['claims', 'pico']
    paper_id: str | None = Field(None, max_length=100)


@app.post('/api/analyses/{run_id}/reader')
def reading_proposals(run_id: str, request: ReaderRequest):
    result = get_run(run_id)
    if request.kind == 'claims':
        text = result['input']
    else:
        evidence = next((e for e in result['evidence'] if e['paper']['id'] == request.paper_id), None)
        if not evidence:
            raise HTTPException(404, 'Choose a study in this analysis')
        if set(evidence['study']['types']) & {'REVIEW', 'SYSTEMATIC_REVIEW', 'META_ANALYSIS', 'STUDY_PROTOCOL'}:
            raise HTTPException(422, 'This record summarizes studies or describes a protocol. Choose a completed primary study for population, intervention, comparator and results.')
        paper = evidence['paper']
        text = paper.get('abstract', '')
        if not text.strip():
            raise HTTPException(422, 'This record has no local abstract to read')
    try:
        return {**reader_propose(text, request.kind), 'paper_id': request.paper_id if request.kind == 'pico' else None}
    except httpx.TimeoutException as error:
        raise HTTPException(504, 'The local reader timed out. Your existing analysis and notes are safe.') from error
    except httpx.HTTPError as error:
        raise HTTPException(503, 'Start the local reading model with scripts/start_reader.ps1. Keyword analysis remains available.') from error
    except (ValueError, KeyError, TypeError, IndexError) as error:
        raise HTTPException(422, 'No reading accepted: the source or model output could not be verified.') from error
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error


@app.get("/api/health")
def health():
    p = pipeline()
    abstracts = sum(bool(paper.get('abstract')) for paper in p.papers)
    return {"status": "ok", "version": __version__, "snapshot": p.snapshot, "taxa": len(p.taxa), "papers": len(p.papers), "abstracts_available": abstracts, "corpus_mode": "PUBLIC_DISTRIBUTABLE_ONLY" if p.public_only else "LOCAL_CACHE_ALLOWED", "literature_coverage": "FULL_LOCAL_ABSTRACT_CACHE" if abstracts == len(p.papers) else "PARTIAL_ABSTRACT_COVERAGE", "offline": p.client.offline, "passages": len(p.passages) + len(p.extra_passages), "collections": 1 + bool(p.extra_passages), "chembl_assays": len(p.mechanism_records), "outcome_model_trained": (ROOT / '.cache/outcome_model.joblib').exists(), "encoder_installed": p.index.encoder.available, "reranker_installed": p.index.reranker.available, "study_model_trained": p.study_model.model is not None, "mode": "LOCAL_LIVE_PIPELINE", "network_required_for_cached_analysis": False}


@app.get("/api/passages")
def passages():
    withdrawn=pipeline().withdrawn()
    return [{k: p.get(k) for k in ("id", "title", "text", "source_id", "licence", "context", "url", "date", "community", "collection")} for p in pipeline().passages + pipeline().extra_passages if p['id'] not in withdrawn and p['source_id'] not in withdrawn]


@app.get("/api/search")
def search(q: str = Query(min_length=2, max_length=150), kind: str | None = None):
    return {"results": pipeline().search(q, kind)}


@app.post("/api/analyses", response_model=AnalysisRecord)
def analyze(request: AnalysisRequest):
    p = pipeline()
    source = None
    if request.passage_id:
        source = next((row for row in p.passages + p.extra_passages if row["id"] == request.passage_id), None)
        if not source:
            raise HTTPException(404, "Historical passage not found")
        text = source["title"] + "\n\n" + source["text"]
        source = {k: v for k, v in source.items() if k != "text"}
    else:
        text = request.text or ""
        source = {"id": "user-provided", "title": request.source_title, "url": None, "licence": "USER_RIGHTS_UNVERIFIED", "context": "Researcher input, not independently verified historical provenance", "community": None}
    if not text.strip():
        raise HTTPException(422, "Supply a passage_id or nonempty text")
    try:
        note = p.store.case_note_record({'source': source, 'input': text})
        retained = [{k: reference[k] for k in ('taxon_id', 'condition_id', 'paper_id')} for reference in (note or {}).get('evidence_citations', [])]
        result = p.analyze(text, source=source, method=request.retrieval, name_to_inspect=request.name_to_inspect, retained_references=retained)
        result = {**result, "researcher_reviews": p.store.reviews(result["run_id"], result),
                  'handoff_receipts': p.store.handoffs(result['run_id']),
                  'saved_version': {'current_code': result.get('code_fingerprint') == p.code_fingerprint}}
        result.update(case_fields(result, p))
        result["research_brief"] = research_brief(result)
        return result
    except (ValueError, RuntimeError) as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/uploads/text")
async def upload_text(file: UploadFile = File()):
    body = await file.read(200001)
    if len(body) > 200000:
        raise HTTPException(413, "Text upload exceeds 200KB")
    if not (file.filename or "").lower().endswith(".txt"):
        raise HTTPException(415, "Only UTF-8 .txt files are accepted; no PDF/OCR is claimed")
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(422, "Expected UTF-8 text") from error
    if len(text) > 50000:
        raise HTTPException(413, "Passage exceeds 50,000 characters")
    return analyze(AnalysisRequest(text=text, source_title=(file.filename or "Uploaded text")[:200]))


def upgrade_legacy(result):
    """Analyses stored before comparability screening and counterfactuals existed are marked
    as not screened, never silently re-scored with today's rules."""
    for e in result['evidence']:
        e.setdefault('comparability', not_assessed())
        anchor_legacy_outcome(e)
        if 'screening' not in e['comparability']:
            # Summary fields added later are derived from the stored checks, not recomputed checks.
            e['comparability'] = summarize(e['comparability']['checks'])
    if 'identity_counterfactuals' not in result:
        result['identity_counterfactuals'] = counterfactuals(result)


def get_run(run_id):
    if not re.fullmatch(r"[0-9a-f]{24}", run_id):
        raise HTTPException(404, "Analysis not found")
    result = pipeline().store.get(run_id)
    if not result:
        raise HTTPException(404, "Analysis not found")
    upgrade_legacy(result)
    p=pipeline();withdrawn=p.withdrawn()
    for key, references in result.get('historical_identity_references', {}).items():
        result['historical_identity_references'][key] = [reference for reference in references if not {reference['source']['id'], reference['source'].get('source_id')} & withdrawn]
        for reference in result['historical_identity_references'][key]:
            for excerpt in reference['excerpts']:
                excerpt['names'] = [name for name in excerpt['names'] if name['candidate_id'] not in withdrawn]
            reference['excerpts'] = [excerpt for excerpt in reference['excerpts'] if excerpt['names']]
    if result['source']['id'] in withdrawn or result['source'].get('source_id') in withdrawn:
        raise HTTPException(410,'Historical source withdrawn from active views')
    removed_taxa={c['taxon_id'] for r in result['resolutions'] for c in r['candidates'] if c['taxon_id'] in withdrawn}
    if removed_taxa or 'chembl' in withdrawn or any(a['id'] in withdrawn or a['molecule_chembl_id'] in withdrawn or a['target']['target_chembl_id'] in withdrawn for a in result.get('compound_assay_leads', [])):
        for resolution in result['resolutions']:
            resolution['candidates']=[c for c in resolution['candidates'] if c['taxon_id'] not in withdrawn]
            if not resolution['candidates']:resolution['status']='UNRESOLVED'
        result['evidence']=[e for e in result['evidence'] if e['taxon_id'] not in withdrawn]
        result['compound_assay_leads']=assay_leads(result['evidence'], p.mechanism_records, withdrawn)
        result['graph']=p.make_graph(result)
        result['conflicts']=conflict_groups(result['evidence'])
        result['identity_counterfactuals']=counterfactuals(result)
    result = p.apply_publication_policy(result, withdrawn)
    result['researcher_reviews']=p.store.reviews(run_id, result)
    result['handoff_receipts']=p.store.handoffs(run_id)
    result['saved_version']={'current_code': result.get('code_fingerprint') == p.code_fingerprint,
                             'scope': 'Saved per-record outputs retain their original code and data. Current publication exclusions filter active views and refresh derived summaries without rewriting saved notes. Analyze again to apply current source-reading checks.'}
    result.update(case_fields(result, p))
    result['research_brief']=research_brief(result)
    return result


def case_fields(result, p):
    return {'case_note': p.store.case_note(result['run_id'], result),
            'case_source_key': source_key(result), 'case_note_choices': case_choices(result)}


@app.get('/api/analyses/{run_id}/case-note')
def case_note(run_id: str):
    return {'case_note': get_run(run_id)['case_note']}


@app.get('/api/publications/status')
def current_publication_status():
    p = pipeline()
    with p.index.lock:
        return publication_status(p.index.papers, p.withdrawn())


class QuestionSearchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=5, max_length=500)
    name_key: str = Field(min_length=1, max_length=200)
    taxon_ids: list[str] = Field(min_length=1, max_length=2)


@app.post('/api/analyses/{run_id}/question-search')
def question_search(run_id: str, request: QuestionSearchRequest):
    result = get_run(run_id)
    group = next((g for g in result.get('identity_counterfactuals', []) if g['key'] == request.name_key), None)
    allowed = {b['taxon_id'] for b in (group or {}).get('branches', [])}
    if not group or not set(request.taxon_ids) <= allowed:
        raise HTTPException(422, 'Choose plants belonging to this source name')
    p = pipeline()
    try:
        taxa = [p.taxmap[id] for id in request.taxon_ids]
        comparison = compare_question(p.index, taxa, request.question, withdrawn=p.withdrawn())
    except (ValueError, KeyError) as error:
        raise HTTPException(422, str(error)) from error
    return {**comparison, 'run_id': run_id, 'name_key': group['key'],
            'code_fingerprint': p.code_fingerprint,
            'source_sha256': digest(result['input']),
            'source_title': result['source']['title'],
            'source_wording': result['input'], 'snapshot_sha256': p.snapshot,
            'source_assertion_policy': 'The question is the reader\'s, not a claim attributed to the source. Saved research decisions are unchanged.'}


@app.put('/api/analyses/{run_id}/case-note')
def save_case_note(run_id: str, draft: CaseDraft):
    result = get_run(run_id)
    try:
        note = build_note(draft, result)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    pipeline().store.put_case_note(run_id, note)
    active = get_run(run_id)
    return {'case_note': active['case_note'], 'research_brief': active['research_brief']}


@app.delete('/api/analyses/{run_id}/case-note')
def delete_case_note(run_id: str):
    get_run(run_id)
    pipeline().store.delete_case_note(run_id)
    active = get_run(run_id)
    return {'case_note': None, 'research_brief': active['research_brief']}


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_kind: Literal["identity", "evidence"]
    target_id: str = Field(min_length=1, max_length=200)
    decision: Literal["ACCEPT", "REJECT", "INSUFFICIENT_INFORMATION"]
    reason: str = Field(min_length=3, max_length=1000)
    reviewer: str = Field("Local researcher", min_length=1, max_length=80)


@app.get('/api/analyses/{run_id}/handoff')
def handoff_export(run_id: str):
    result = get_run(run_id)
    try:
        packet = export_packet(result, result.get('handoff_receipts', []))
    except HandoffCapacityError as error:
        raise HTTPException(413, 'Too many retained notes for one portable handoff. Saved work is unchanged; use Full record (JSON) and Research brief (Markdown) as backups.') from error
    body = json.dumps(packet, ensure_ascii=False, indent=2).encode('utf8')
    if len(body) > MAX_HANDOFF_BYTES:
        raise HTTPException(413, 'This handoff exceeds the 2 MB restore limit. Your saved work is unchanged; use the full JSON record and Markdown brief as backups.')
    return Response(body, media_type='application/json',
                    headers={'Content-Disposition': f'attachment; filename="foliatrace-{run_id}-handoff.json"'})


@app.post('/api/research/handoff', response_model=AnalysisRecord)
async def handoff_restore(file: UploadFile = File()):
    body = await file.read(MAX_HANDOFF_BYTES + 1)
    if len(body) > MAX_HANDOFF_BYTES:
        raise HTTPException(413, 'Handoff exceeds 2 MB; no research data was changed')
    if not (file.filename or '').lower().endswith('.json'):
        raise HTTPException(415, 'Select a FoliaTrace research handoff JSON file')
    def unique_pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('Duplicate JSON keys are not accepted')
            obj[key] = value
        return obj
    try:
        raw = json.loads(body.decode('utf-8-sig'), object_pairs_hook=unique_pairs,
                         parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite JSON number')))
        result, reviews, receipt = await run_in_threadpool(prepare_restore, raw, pipeline())
        await run_in_threadpool(pipeline().store.restore_handoff, result, reviews, receipt)
        return get_run(result['run_id'])
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError) as error:
        raise HTTPException(422, 'Cannot restore handoff: ' + str(error)[:300]) from error


def review_targets(result):
    identities = {f"{c['key']}::{b['taxon_id']}" for c in result.get("identity_counterfactuals", []) for b in c["branches"]}
    return {"identity": identities, "evidence": {e["id"] for e in result["evidence"]}}


@app.get("/api/analyses/{run_id}", response_model=AnalysisRecord)
def analysis(run_id: str):
    return get_run(run_id)


@app.get("/api/analyses/{run_id}/reviews")
def list_reviews(run_id: str):
    return {"reviews": get_run(run_id)["researcher_reviews"]}


@app.put("/api/analyses/{run_id}/reviews")
def save_review(run_id: str, review: ReviewRequest):
    result = get_run(run_id)
    if review.target_id not in review_targets(result)[review.target_kind]:
        raise HTTPException(404, "Review target is not part of this analysis")
    pipeline().store.put_review(run_id, review.model_dump())
    active = get_run(run_id)
    return {"reviews": active["researcher_reviews"], "research_brief": active["research_brief"]}


@app.delete("/api/analyses/{run_id}/reviews/{target_kind}/{target_id:path}")
def delete_review(run_id: str, target_kind: Literal["identity", "evidence"], target_id: str):
    get_run(run_id)
    pipeline().store.delete_review(run_id, target_kind, target_id)
    active = get_run(run_id)
    return {"reviews": active["researcher_reviews"], "research_brief": active["research_brief"]}


@app.get("/api/graph/{run_id}")
def graph(run_id: str, focus: str | None = None, predicate: str | None = None, source_id: str | None = None, limit: int = Query(100, ge=1, le=300)):
    result=get_run(run_id)
    if pipeline().withdrawn() or result.get('publication_status', {}).get('excluded_ids'):
        edges=[e for e in result['graph']['edges'] if (not focus or e['subject']==focus or e['object']==focus) and (not predicate or e['predicate']==predicate) and (not source_id or e['provenance']['source_id']==source_id)][:limit]
        ids={e[k] for e in edges for k in ('subject','object')}
        return {'edges':edges,'nodes':[n for n in result['graph']['nodes'] if n['id'] in ids]}
    return pipeline().store.neighborhood(run_id, focus, predicate, source_id, limit)


@app.get("/api/sources/{source_id}")
def source(source_id: str):
    p = pipeline()
    if source_id in p.withdrawn():raise HTTPException(410,'Source withdrawn from active views')
    if source_id in p.papermap:
        if publication_excluded(p.papermap[source_id], p.withdrawn()):
            raise HTTPException(410, 'Publication withdrawn from active views')
        return p.papermap[source_id]
    if source_id in p.taxmap:
        return p.taxmap[source_id]
    record = next((x for x in p.passages + p.extra_passages if x["id"] == source_id), None)
    if record:
        if record.get('source_id') in p.withdrawn():raise HTTPException(410,'Source withdrawn from active views')
        return record
    raise HTTPException(404, "Source not in approved local snapshot")


@app.get("/api/benchmarks")
def benchmark_results():
    path = ROOT / "reports" / "benchmark" / "metrics.json"
    result = read_json(path) if path.exists() else {"status": "NOT_RUN"}
    learned = ROOT / 'reports/outcome_model.json'
    if learned.exists():
        result['outcome_model'] = read_json(learned)
    for name in ('retrieval_external', 'use_role_audit', 'product_coverage', 'product_evaluation', 'known_answers', 'unseen_books', 'independent_records', 'expert_review', 'regulator_agreement', 'folklore_blind', 'lead_foresight', 'free_text_blind', 'free_text_blind_round9', 'free_text_blind_round10'):
        path = ROOT / 'reports' / (name + '.json')
        if path.exists():
            result[name] = read_json(path)
    reference = ROOT / 'reports/trace_eval/reference_nccih.json'
    if reference.exists():
        data = read_json(reference)
        history = []
        for n in (1,):  # the blind first run; intermediate debugging runs are kept in reports/trace_eval only
            earlier = ROOT / f'reports/trace_eval/reference_nccih_run{n}.json'
            if earlier.exists():
                history.append(read_json(earlier)['summary'])
        result['trace_reference'] = {'summary': data['summary'], 'panel': data['panel'], 'history': history,
                                     'rows': [{k: r.get(k) for k in ('id', 'text', 'species_traced', 'use', 'reference', 'agent', 'outcome', 'strict', 'source', 'seconds')} for r in data['rows']]}
    external = ROOT / 'reports/trace_eval/reference_external.json'
    panel = ROOT / 'benchmark/trace_eval/reference_claims_external.json'
    if external.exists() and panel.exists():
        data, blind = read_json(external), read_json(panel).get('blind_run') or {}
        result['trace_external'] = {'summary': data['summary'], 'blind': {k: blind.get(k) for k in ('by', 'date', 'agree', 'partial', 'overclaim', 'underclaim', 'miss', 'notes')},
                                    'rows': [{k: r.get(k) for k in ('id', 'text', 'species_traced', 'use', 'reference', 'agent', 'outcome', 'strict', 'source')} for r in data['rows']]}
    scope = ROOT / 'reports/trace_eval/scope_panel.json'
    if scope.exists():
        data = read_json(scope)
        result['trace_scope'] = {'summary': data['summary'], 'rules': data['panel'].get('rules'),
                                 'rows': [{k: r.get(k) for k in ('id', 'group', 'text', 'agent', 'accept', 'pass', 'misattributed', 'seconds')} for r in data['rows']]}
    trace_eval = ROOT / 'reports/trace_eval/claims_step1.json'
    if trace_eval.exists():
        data = read_json(trace_eval)
        result['trace_eval'] = {'summary': data['summary'], 'run_at': data.get('run_at'), 'version': data.get('version')}
        holdout = ROOT / 'reports/trace_eval/claims_holdout_step1.json'
        if holdout.exists():
            data = read_json(holdout)
            result['trace_eval']['holdout'] = {'summary': data['summary'], 'run_at': data.get('run_at'), 'version': data.get('version')}
    audit = ROOT / 'benchmark/gold/book_statement_audit.json'
    if audit.exists():
        result['book_statement_audit'] = {k: v for k, v in read_json(audit).items() if k != 'items'}
    result['build_scope'] = 'Reference and component figures retain their original evaluation builds and label tiers. The current Evidence Desk workflow has separate development verification; older figures are not whole-product accuracy for this release.'
    return result


@app.get('/api/research/chemistry')
def chemical_snapshot():
    p = pipeline()
    path = p.data_dir / 'mechanisms.json'
    if not path.exists():
        return {'records': [], 'mappings': [], 'failures': [], 'publications': {}, 'status': 'NOT_INSTALLED'}
    result = read_json(path)
    withdrawn = p.withdrawn()
    if 'chembl' in withdrawn:
        raise HTTPException(410, 'ChEMBL records withdrawn from active views')
    result['records'] = [r for r in result['records'] if not {r['id'], r['molecule_chembl_id'], r['target']['target_chembl_id']} & withdrawn]
    result['publications'] = {}
    for c in p.compounds:
        publications = []
        for paper in p.papers:
            if publication_excluded(paper, withdrawn):
                continue
            if match := re.search(r'\b' + re.escape(c['name']) + r'\b', paper['abstract'], re.I):
                publications.append({'paper_id': paper['id'], 'title': paper['title'], 'url': paper['url'], 'licence': paper['licence'], 'supporting_text': paper['abstract'][max(0, match.start()-100):min(len(paper['abstract']), match.end()+140)], 'scope': 'Text co-mention only. No verified plant-constituent or therapeutic relation.'})
        result['publications'][str(c['cid'])] = publications
    return result


@app.get('/api/research/corpus')
def historical_corpus(format: Literal['json', 'csv'] = 'json'):
    p = pipeline()
    path = ROOT / 'reports/corpus_mining.json'
    # Local extraction is bounded and offline. Rebuild under one lock, publish
    # atomically, and keep statement-anchor migrations from the previous build.
    with _corpus_lock:
        result = read_json(path) if path.exists() else None
        if result is None or result.get('snapshot_sha256') != p.snapshot or result.get('code_fingerprint') != p.code_fingerprint:
            result = mine_corpus(p, previous=result)
            write_json(path, result)
    result['build_status'] = 'CURRENT'
    withdrawn = p.withdrawn()
    hidden = {s['id'] for s in p.passages + p.extra_passages if s['source_id'] in withdrawn}
    result['records'] = [r for r in result['records'] if r['source_id'] not in withdrawn | hidden]
    result['collections'] = dict(Counter(s.get('collection') or 'Culpeper 1850' for s in p.passages + p.extra_passages if s['id'] not in withdrawn | hidden))
    result['conditions'] = dict(Counter(c['id'] for r in result['records'] for c in r['conditions']))
    result['roles'] = dict(Counter(r.get('statement_role', 'LEGACY_ROLE_NOT_SCREENED') for r in result['records']))
    if format == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['source_id', 'collection', 'edition', 'plant_wording', 'historical_statement', 'span_start', 'span_end', 'condition_retrieval_aids', 'parts', 'preparations', 'relation_scope', 'negation_flag', 'source_url', 'source_licence', 'human_reviewed', 'statement_role', 'source_topic_assertions'])
        for r in result['records']:
            values = [r['source_id'], r['collection'], r['date'], '; '.join(n['text'] for n in r['names']), r['statement']['text'], r['statement']['start'], r['statement']['end'], '; '.join(c['id'] for c in r['conditions']), '; '.join(p['text'] for p in r['parts']), '; '.join(p['text'] for p in r['preparations']), r['scope'], r['negated'], r['url'], r['licence'], False, r.get('statement_role', 'LEGACY_ROLE_NOT_SCREENED')]
            values.append(json.dumps(r['conditions'], ensure_ascii=False))
            writer.writerow(["'" + str(v) if str(v).lstrip().startswith(('=', '+', '-', '@')) else str(v) for v in values])
        return Response(output.getvalue(), media_type='text/csv', headers={'Content-Disposition': 'attachment; filename="foliatrace-traditional-uses.csv"'})
    return result


@app.get('/api/research/evidence-map')
def evidence_map(format: Literal['json', 'csv'] = 'json'):
    path = ROOT / 'reports/evidence_map.json'
    if not path.exists():
        raise HTTPException(503, 'Build the research map with scripts/build_evidence_map.py')
    result = read_json(path)
    p = pipeline()
    status = publication_status(p.index.papers, p.withdrawn())
    if (status['excluded_ids'] or p.withdrawn()) and result.get('publication_policy_sha256') != status['policy_sha256']:
        raise HTTPException(503, 'Rebuild the evidence atlas after a publication exclusion. Source reading and current analyses remain available.')
    result['build_status'] = 'CURRENT' if result.get('snapshot_sha256') == p.snapshot and result.get('code_fingerprint') == p.code_fingerprint else 'PREVIOUS_BUILD'
    if result['build_status'] == 'PREVIOUS_BUILD':
        result['build_warning'] = 'This map was generated by an earlier build. Its study summaries may differ from a new analysis. Rebuild with scripts/build_evidence_map.py.'
    if format == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['plant', 'topic', 'historical_statements', 'books', 'modern_research_state', 'human_studies', 'syntheses', 'laboratory_studies', 'favourable', 'no_benefit', 'independent_records', 'independent_places', 'recorded_poisonous', 'lead_score', 'key_study', 'key_study_url', 'eligible_source_statements', 'uncertain_source_links', 'priority_components', 'source_statement_ids', 'isolated_plant_studies', 'summary_basis', 'summary_source_ids'])
        for r in result['rows']:
            best = r.get('best_study') or {}
            values = [r['taxon'], r['topic'], r['historical_statements'], '; '.join(r['books']), r['state'], r['human_studies'], r['syntheses'], r['preclinical_studies'], r['favourable'], r['no_benefit'], (r.get('independent_use') or {}).get('records', 0), (r.get('independent_use') or {}).get('places', 0), bool(r.get('recorded_poisonous')), r['lead_score'], best.get('title', ''), best.get('url', ''), r.get('direct_statements', ''), r.get('uncertain_statements', ''), json.dumps(r.get('priority_components', {})), '; '.join(s['source_id'] + ':' + s['claim_id'] for s in r.get('statements', []))]
            values.extend([r.get('isolated_plant_studies', ''), (r.get('assessment_basis') or {}).get('kind', ''), '; '.join((r.get('assessment_basis') or {}).get('paper_ids', []))])
            writer.writerow(["'" + str(v) if str(v).lstrip().startswith(('=', '+', '-', '@')) else str(v) for v in values])
        return Response(output.getvalue(), media_type='text/csv', headers={'Content-Disposition': 'attachment; filename="foliatrace-research-map.csv"'})
    foresight = ROOT / 'reports/lead_foresight.json'
    if foresight.exists():
        # The time-split check of this ranking travels with it, so the order is read with its record.
        result['foresight'] = read_json(foresight)['cutoffs'].get('2010')
    return result


@lru_cache(maxsize=1)
def outcome_model():
    metadata = ROOT / 'reports/outcome_model.json'
    return OutcomeModel.load(ROOT / '.cache/outcome_model.joblib', read_json(metadata) if metadata.exists() else {})


@lru_cache(maxsize=2)
def knowledge_index(snapshot, code_fingerprint, withdrawal_ids):
    return KnowledgeIndex(historical_corpus())


@app.get('/api/research/knowledge-search')
def knowledge_search(q: str = Query(min_length=2, max_length=200), method: Literal['bm25', 'embedding', 'hybrid', 'rerank'] = 'bm25', limit: int = Query(20, ge=1, le=50), collection: str | None = Query(None, max_length=80), condition: str | None = Query(None, max_length=80), role: str | None = Query(None, max_length=80)):
    p = pipeline()
    index = knowledge_index(p.snapshot, p.code_fingerprint, tuple(sorted(p.withdrawn())))
    try:
        return {'query': q, 'method': method, 'results': index.search(q, method=method, limit=limit, collection=collection, condition=condition, role=role), 'scope': 'Ranked historical statements, not answers or evidence of therapeutic benefit. Collection, condition and role filters apply before candidate selection and ranking. Similar wording does not establish medical equivalence.'}
    except (ValueError, RuntimeError) as error:
        raise HTTPException(422, str(error)) from error


class OutcomeRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    run_id: str = Field(pattern=r'^[a-f0-9]{24}$')
    paper_id: str = Field(min_length=1, max_length=60)
    evidence: str = Field(min_length=15, max_length=12000)
    outcome: str = Field(min_length=2, max_length=500)
    intervention: str = Field(min_length=2, max_length=500)
    comparator: str = Field(min_length=2, max_length=500)


class ComparisonRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    passage_ids: list[str] = Field(min_length=2, max_length=4)


@app.post('/api/research/compare-sources')
def compare_sources(request: ComparisonRequest):
    if len(set(request.passage_ids)) != len(request.passage_ids):
        raise HTTPException(422, 'Choose different historical passages')
    results = [analyze(AnalysisRequest(passage_id=id, retrieval='bm25')) for id in request.passage_ids]
    taxa = {}
    for result in results:
        for group in result['identity_counterfactuals']:
            for b in group['branches']:
                taxa.setdefault(b['taxon_id'], {'id': b['taxon_id'], 'name': b['name'], 'sources': []})['sources'].append({'source_id': result['source']['id'], 'historical_name': group['label'], 'status': group['status']})
    return {'scope': 'Comparison of recorded uses and candidate branches. Shared candidates or condition terms are research links, not proof of a shared historical identity or effective treatment.', 'sources': [{'source': r['source'], 'run_id': r['run_id'], 'claims': r['historical_claims'], 'names': r['identity_counterfactuals'], 'evidence_records': len(r['evidence']), 'abstracts': len({e['paper']['id'] for e in r['evidence']}), 'conditions': r['conditions']} for r in results], 'candidate_links': list(taxa.values()), 'shared_candidate_ids': [id for id, t in taxa.items() if len({s['source_id'] for s in t['sources']}) > 1], 'snapshot_sha256': results[0]['snapshot_sha256'], 'code_fingerprint': results[0]['code_fingerprint']}


@app.post('/api/research/outcome-direction')
def predict_outcome(request: OutcomeRequest):
    result = get_run(request.run_id)
    paper = next((e['paper'] for e in result['evidence'] if e['paper']['id'] == request.paper_id), None)
    if not paper:
        raise HTTPException(404, 'Publication is not part of this active analysis')
    if request.evidence not in paper['abstract']:
        raise HTTPException(422, 'Select an exact passage from this publication abstract')
    # A valid quotation does not establish an arbitrary user-entered comparison.
    # Lexical context is a conservative gate, not semantic PICO verification.
    words = set(normalize(paper['abstract']).split())
    stop = {'the', 'and', 'with', 'versus', 'compared', 'to', 'of', 'in', 'a', 'an', 'for', 'group'}
    checks = {}
    for field in ('outcome', 'intervention', 'comparator'):
        terms = {w for w in normalize(getattr(request, field)).split() if len(w) > 2 and w not in stop}
        checks[field] = 'LEXICAL_CONTEXT_PRESENT_NOT_SEMANTICALLY_VERIFIED' if terms and terms & words else 'NOT_ESTABLISHED_IN_ABSTRACT'
    if any(v == 'NOT_ESTABLISHED_IN_ABSTRACT' for v in checks.values()):
        prediction = {'status': 'QUESTION_CONTEXT_NOT_ESTABLISHED', 'direction': None, 'scope': 'The supplied intervention, comparator or outcome could not be linked lexically to this abstract. Check the actual study comparison or consult the full text; no direction is proposed.'}
    else:
        prediction = outcome_model().predict(request.evidence, request.outcome, request.intervention, request.comparator)
    prediction['question_context_checks'] = checks
    return {**prediction, 'paper_id': paper['id'], 'supporting_text': request.evidence, 'question': {k: getattr(request, k) for k in ('outcome', 'intervention', 'comparator')}, 'provenance': paper['provenance'], 'licence': paper['licence'], 'stored_as_scientific_fact': False}


def refuse_if_offline():
    """The research-desk lookups honour the same switches as the trace: nothing leaves the computer offline."""
    flags = ('FOLIATRACE_OFFLINE', 'FOLIATRACE_PUBLIC_CORPUS_ONLY')
    if any(os.environ.get(f, '').lower() in {'1', 'true', 'yes'} for f in flags):
        raise HTTPException(503, 'Offline mode: external lookups are turned off')


@app.get("/api/taxonomy/live")
def taxonomy_live(name: str = Query(min_length=3, max_length=120)):
    refuse_if_offline()
    try:
        result, provenance = ScientificClient().json("https://api.gbif.org/v1/species/match?" + urlencode({"name": name, "kingdom": "Plantae", "verbose": "true"}))
        return {"result": result, "provenance": provenance, "limitation": "Service match confidence is not historical identity probability; not automatically inserted into local graph."}
    except Exception as error:
        raise HTTPException(502, f"Public taxonomy service unavailable: {type(error).__name__}") from error


@app.get('/api/taxonomy/verify-scientific')
def verify_scientific(name: str = Query(min_length=3, max_length=120)):
    refuse_if_offline()
    try:
        response, provenance = ScientificClient().json('https://verifier.globalnames.org/api/v1/verifications/' + quote(name, safe=''))
        names = response.get('names', []) if isinstance(response, dict) else response
        row = names[0] if names else {}
        candidates = ([row['bestResult']] if row.get('bestResult') else []) + row.get('bestResults', [])
        return {'query': name, 'match_type': row.get('matchType'), 'results': [{k: c.get(k) for k in ('dataSourceTitleShort', 'matchedName', 'currentCanonicalSimple', 'taxonomicStatus', 'recordId', 'outlink')} for c in candidates], 'provenance': provenance, 'scope': 'External scientific-name verification, not historical vernacular interpretation. No result is automatically attached to the passage or inserted into the local knowledge graph.'}
    except Exception as error:
        raise HTTPException(502, 'GNverifier unavailable: ' + type(error).__name__) from error


@app.get("/api/citations/{paper_id}/verify-live")
def verify_live(paper_id: str):
    p = pipeline()
    paper = p.papermap.get(paper_id)
    if not paper:
        raise HTTPException(404, "Citation not registered in snapshot")
    if publication_excluded(paper, p.withdrawn()):
        raise HTTPException(410, 'Publication withdrawn from active views')
    refuse_if_offline()
    try:
        if paper_id.startswith('PMID'):
            row = next(iter(fetch_records(ScientificClient(), [paper['pmid']])), {})
            checks = {"pmid": row.get("pmid") == paper.get("pmid"), "title": row.get("title") == paper["title"], "doi": row.get("doi") == paper.get("doi"), "not_retracted": row.get("retracted") is False}
            return {"checks": checks, "metadata_match": all(checks.values()), "provenance": paper["provenance"], "entailment": "NOT_ESTABLISHED_BY_METADATA_LOOKUP"}
        result, provenance = ScientificClient().json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode({"query": f"PMCID:{paper_id}", "format": "json", "resultType": "core", "pageSize": 1}))
        rows = result.get("resultList", {}).get("result", [])
        row = rows[0] if rows else {}
        checks = {"pmcid": row.get("pmcid") == paper_id, "title": row.get("title") == paper.get("original_title",paper["title"]), "doi": row.get("doi") == paper.get("doi"), "pmid": row.get("pmid") == paper.get("pmid")}
        return {"checks": checks, "metadata_match": all(checks.values()), "provenance": provenance, "entailment": "NOT_ESTABLISHED_BY_METADATA_LOOKUP"}
    except Exception as error:
        raise HTTPException(502, f"Citation service unavailable: {type(error).__name__}") from error


@app.get("/api/exports/{run_id}")
def export(run_id: str, format: Literal["json", "csv", "bibtex", "graph", "brief"] = "json"):
    result = get_run(run_id)
    if format == "brief":
        return Response(brief_markdown(result['research_brief']), media_type="text/markdown", headers={"Content-Disposition": f'attachment; filename="foliatrace-{run_id}-brief.md"'})
    if format in ("json", "graph"):
        value = result if format == "json" else {"graph": result["graph"], "source": result["source"], "researcher_reviews": result["researcher_reviews"], "limitations": result["limitations"], "publication_status": result.get('publication_status')}
        return Response(json.dumps(value, ensure_ascii=False, indent=2), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="foliatrace-{run_id}-{format}.json"'})
    unique = {e["paper"]["id"]: e["paper"] for e in result["evidence"]}
    if format == "bibtex":
        def escape(value):
            return str(value or "").replace("\\", " ").replace("{", "(").replace("}", ")")
        text = "\n\n".join("@article{" + p["id"] + ",\n" + ",\n".join(f"  {k} = {{{escape(v)}}}" for k, v in [("title", p["title"]), ("author", p["authors"]), ("year", p["year"]), ("doi", p.get("doi")), ("url", p["url"]), ("note", "License: " + p["licence"])]) + "\n}" for p in unique.values())
        return Response(text, media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="foliatrace-{run_id}.bib"'})
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["taxon_id", "condition", "identity_qualifier", "identity_review", "paper_id", "title", "evidence_types", "relation", "reported_finding", "first_blocking_check", "comparability_screening", "supporting_text", "url", "licence", "evidence_review", "review_reason", "source_rights", "source_id", "source_title", "source_url", "source_date", "reviewer", "review_created_at", "review_origin_analysis", "review_retained", "identity_review_notes", "historical_statement_comparisons", "candidate_preparation_wording", "study_methods_sources", "author_reported_results", "automated_endpoint_statements", "candidate_result_scope"])
    def safe(value):
        value = str('' if value is None else value)
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
    reviews = {(r["target_kind"], r["target_id"]): r for r in result["researcher_reviews"]}
    identity_reviews = {}
    identity_notes = {}
    for (kind, target), r in reviews.items():
        if kind == "identity":
            identity_reviews.setdefault(target.split("::")[-1], []).append(r["decision"] + " (" + target.split("::")[0] + ")")
            identity_notes.setdefault(target.split('::')[-1], []).append({k: r.get(k) for k in ('target_id', 'decision', 'reason', 'reviewer', 'created_at', 'origin_run_id', 'carried_forward')})
    for e in result["evidence"]:
        review = reviews.get(("evidence", e["id"]))
        values = [e['taxon_id'], e['condition_id'], e['identity_qualifier'],
                  '; '.join(identity_reviews.get(e['taxon_id'], [])) or 'UNREVIEWED',
                  e['paper']['id'], e['paper']['title'], ';'.join(e['study']['types']),
                  e['relation']['relation'], (e['relation'].get('reported_finding') or {}).get('direction'),
                  (e.get('comparability') or {}).get('first_blocking_check') or 'NONE',
                  (e.get('comparability') or {}).get('screening'), e['relation']['supporting_text'],
                  e['paper']['url'], e['paper']['licence'], review['decision'] if review else 'UNREVIEWED',
                  review['reason'] if review else '', result['source']['licence']]
        values += [result['source'].get(k) for k in ('id', 'title', 'url', 'date')]
        values += [(review or {}).get(k, '') for k in ('reviewer', 'created_at', 'origin_run_id', 'carried_forward')]
        values.append(json.dumps(identity_notes.get(e['taxon_id'], []), ensure_ascii=False))
        values.append(json.dumps(e.get('historical_contexts', []), ensure_ascii=False))
        values.append(json.dumps(e['study'].get('preparation_attribution'), ensure_ascii=False))
        values.append(json.dumps(e['paper'].get('methods_contexts', []), ensure_ascii=False))
        values.append(json.dumps(e['paper'].get('reported_results', []), ensure_ascii=False))
        values.append(json.dumps((e['relation'].get('reported_finding') or {}).get('statements', []), ensure_ascii=False))
        values.append(json.dumps({k:v for k,v in (e['relation'].get('reported_finding') or {}).items() if k in ('candidate_scope_note','unassigned_statements')}, ensure_ascii=False))
        writer.writerow([safe(value) for value in values])
    return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="foliatrace-{run_id}.csv"'})


class TraceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str | None = Field(None, min_length=3, max_length=12000)
    passage_id: str | None = Field(None, max_length=100)
    topics: list[str] | None = Field(None, max_length=3)
    use_ai: bool = True
    fresh: bool = False


@app.post('/api/trace')
def evidence_trace(request: TraceRequest):
    """Stream the Evidence Trace agent as newline-delimited JSON events."""
    p = pipeline()
    source = None
    if request.passage_id:
        row = next((r for r in p.passages + p.extra_passages if r['id'] == request.passage_id), None)
        if not row or row['id'] in p.withdrawn():
            raise HTTPException(404, 'Historical passage not found')
        text = row['title'] + '\n\n' + row['text']
        source = {k: v for k, v in row.items() if k != 'text'}
    else:
        text = (request.text or '').strip()
        source = {'id': 'user-provided', 'title': 'Claim to trace', 'url': None, 'licence': 'USER_RIGHTS_UNVERIFIED',
                  'context': 'Text supplied by the reader; provenance not independently verified', 'community': None}
    if len(text) < 3:
        raise HTTPException(422, 'Enter a claim that names a plant and a use, for example "Chamomile tea helps you sleep."')
    topics = [t.strip()[:60] for t in (request.topics or []) if t and t.strip()] or None

    def stream():
        try:
            for item in trace_agent.run(p, text, source=source, topics=topics, use_ai=request.use_ai, fresh=request.fresh):
                yield json.dumps(item, ensure_ascii=False) + '\n'
        except (ValueError, RuntimeError) as error:
            yield json.dumps({'type': 'error', 'message': str(error)}) + '\n'
    return StreamingResponse(stream(), media_type='application/x-ndjson', headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})


class ReadClaimRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str = Field(min_length=3, max_length=2000)
    use_ai: bool = True


@app.post('/api/trace/read')
def trace_read(request: ReadClaimRequest):
    """Step 1 of the agent only: the plant names and uses it would trace (used by benchmark/trace_eval)."""
    return trace_agent.read_claim(pipeline(), request.text, use_ai=request.use_ai)


@app.post('/api/trace/image')
async def trace_image_text(file: UploadFile = File()):
    """Read the words on a photographed label or book page with the offline Windows OCR engine."""
    import subprocess, sys, tempfile, time as _time
    body = await file.read(8_000_001)
    if len(body) > 8_000_000:
        raise HTTPException(413, 'Image exceeds 8 MB')
    kind = 'png' if body[:8] == b'\x89PNG\r\n\x1a\n' else 'jpg' if body[:3] == b'\xff\xd8\xff' else 'bmp' if body[:2] == b'BM' else None
    if not kind:
        raise HTTPException(415, 'Use a PNG, JPEG or BMP photo')
    if sys.platform != 'win32':
        raise HTTPException(501, 'Photo reading uses the Windows 10/11 OCR engine; paste the text instead')
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f'upload.{kind}'
        path.write_bytes(body)
        started = _time.monotonic()
        try:
            done = await run_in_threadpool(subprocess.run, ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'scripts/ocr_image.ps1'), '-Path', str(path)],
                                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=45)
        except subprocess.TimeoutExpired as error:
            raise HTTPException(504, 'Reading the photo took too long; try a smaller or sharper image') from error
    if done.returncode != 0 or not (done.stdout or '').strip():
        raise HTTPException(422, 'The photo could not be read. Try a sharper, well-lit image, or paste the text.')
    try:
        result = json.loads(done.stdout.strip().splitlines()[-1])
    except ValueError as error:
        raise HTTPException(422, 'The photo could not be read. Try a sharper, well-lit image, or paste the text.') from error
    text = re.sub(r'[ \t]+', ' ', result.get('text') or '').strip()
    if len(text) < 3:
        raise HTTPException(422, 'No readable text was found in this photo. Try a closer, sharper picture of the words.')
    return {'text': text[:12000], 'lines': result.get('lines'), 'language': result.get('language'),
            'engine': 'Windows.Media.Ocr (offline, on this computer)', 'elapsed_seconds': round(_time.monotonic() - started, 2)}


@app.get('/api/trace/examples')
def trace_examples():
    p = pipeline()
    camomile = next((r for r in p.passages if r['title'] == 'CAMOMILE.'), None)
    return {'examples': [
        {'label': 'Grandma’s chamomile tea', 'kind': 'Everyday claim', 'text': 'My grandmother always said chamomile tea helps you sleep and calms an upset stomach.'},
        {'label': 'Echinacea for colds', 'kind': 'Wellness shelf', 'text': 'Echinacea tea helps you get over a cold faster.'},
        {'label': 'St John’s wort', 'kind': 'Online forum', 'text': "St John's wort is a natural remedy for depression and anxiety."},
        {'label': 'Valerian for sleep', 'kind': 'Pharmacy label', 'text': 'Valerian root helps with sleep and anxiety.'},
        {'label': 'Bedtime tea blend', 'kind': 'Two plants', 'text': 'A bedtime tea of chamomile and valerian calms anxiety and helps you sleep.'},
        *([{'label': 'Culpeper, 1652: Camomile', 'kind': 'Historical herbal', 'passage_id': camomile['id'], 'text': camomile['text'][:420]}] if camomile else []),
    ]}


@app.get("/")
def home():
    return FileResponse(ROOT / "frontend" / "index.html")


app.mount("/assets", StaticFiles(directory=ROOT / "frontend"), name="assets")
