"""One publication policy shared by the ZIP builder and repository preparation."""
from pathlib import PurePosixPath

PUBLIC_DOCS = {
    'ai_disclosure.md', 'architecture.md', 'data_card.md', 'data_licence_audit.md', 'devpost_final.md', 'event_log.md',
    'evidence_trace.md', 'method_card.md', 'model_card.md', 'question_search.md', 'reader.md', 'traditional_knowledge_ethics.md',
}
PUBLIC_REPORTS = {
    'outcome_model.json', 'retrieval_external.json', 'use_role_audit.json',
    'product_coverage.json', 'product_evaluation.json', 'known_answers.json',
    'unseen_books.json', 'independent_records.json', 'expert_review.json',
    'regulator_agreement.json', 'folklore_blind.json', 'lead_foresight.json',
    'free_text_blind.json', 'free_text_blind_round9.json', 'free_text_blind_round10.json',
    'corpus_mining.json', 'evidence_map.json',
}
# The evaluation results the app, README and Devpost text cite; intermediate runs stay local.
PUBLIC_TRACE_EVAL = {
    'scope_panel.json', 'scope_panel_gate_compare.json', 'reference_nccih.json', 'reference_nccih_run1.json',
    'reference_external.json', 'claims_step1.json', 'claims_holdout_step1.json',
}
PUBLIC_FILES = {'README.md','LICENSE','package.json','package-lock.json','requirements.in',
                'requirements.lock','app.py','.gitignore','.gitattributes','.env.example'}


def is_public(path):
    p = PurePosixPath(path)
    parts = p.parts
    if any(part in {'__pycache__','node_modules','.cache','.runtime','.venv','local','private','raw'} for part in parts):
        return False
    if p.suffix.lower() in {'.pyc','.sqlite','.db','.zip','.joblib','.onnx','.webm','.vtt'}:
        return False
    if len(parts) == 1:
        return path in PUBLIC_FILES
    if parts[0] == 'docs':
        return len(parts) == 2 and p.name in PUBLIC_DOCS
    if parts[0] == 'reports':
        if len(parts) == 2:
            return p.name in PUBLIC_REPORTS
        if parts[1] == 'benchmark':
            return p.suffix.lower() != '.png'
        if parts[1] == 'trace_eval':
            return len(parts) == 3 and p.name in PUBLIC_TRACE_EVAL
        if parts[1] == 'trace_2026-11-25':
            return len(parts) == 3 and p.suffix.lower() in {'.ndjson', '.json', '.md'}
        if parts[1] == 'trace_2026-11-14':
            return path.endswith('photo_ocr.json')
        return False
    if parts[0] == 'sites':
        return len(parts) > 2 and parts[1] == 'evidence-trace'
    if parts[0] == '.github':
        return path == '.github/workflows/pages.yml'
    return parts[0] in {'src','frontend','scripts','benchmark','data','schemas','tests'}


def public_events(events):
    """Strip a recorded trace for publication: no abstract text, and each study keeps only the one
    sentence its label rests on (a short quotation with its PubMed link), not the reading window.
    Abstracts belong to their publishers (see data/NOTICE.md); the full record stays in .cache/."""
    quotes = {}
    for e in events:
        for study in ((e.get('trace') or {}).get('studies') or []):
            if study.get('reading'):
                quotes[study['key']] = study['reading'].get('quote_start')

    def clean(o):
        if isinstance(o, dict):
            if 'key' in o and 'window' in o:
                o['window'] = [w for w in o['window'] if w.get('start') == quotes.get(o['key'])]
            o.pop('abstract', None)
            for v in o.values():
                clean(v)
        elif isinstance(o, list):
            for v in o:
                clean(v)
        return o
    return [clean(e) for e in events]
