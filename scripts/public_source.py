"""One publication policy shared by the ZIP builder and repository preparation."""
from pathlib import PurePosixPath

PUBLIC_DOCS = {
    'architecture.md', 'ai_disclosure.md', 'model_card.md', 'data_card.md',
    'data_licence_audit.md', 'traditional_knowledge_ethics.md', 'development_timeline.md',
    'method_card.md', 'global_competition_contract_2026-11-05.md',
    'global_competitors_2026-11-05.md', 'global_devpost_submission.md',
    'reader.md', 'student_feedback.md', 'release_2026-11-06.md',
    'question_search.md', 'release_2026-11-13.md',
    'release_2026-11-13_layout_fix.md',
    'release_2026-11-13_accuracy_ux.md', 'dsh_accuracy_audit_2026-11-13.md',
    'interface_rebuild_2026-11-13.md', 'release_2026-11-13_interface_rebuild.md',
    'release_2026-11-13_readability.md',
    'final_review_2026-11-13.md',
    'global_judges_2026-11-13.md',
    'ui_cleanliness_review_2026-11-13.md',
    'global_devpost_submission_2026-11-13.md', 'global_landscape_2026-11-13.md',
    'human_ai_review_2026-11-13.md',
}
PUBLIC_REPORTS = {
    'outcome_model.json', 'retrieval_external.json', 'use_role_audit.json',
    'product_coverage.json', 'product_evaluation.json', 'known_answers.json',
    'unseen_books.json', 'independent_records.json', 'expert_review.json',
    'regulator_agreement.json', 'folklore_blind.json', 'lead_foresight.json',
    'free_text_blind.json', 'free_text_blind_round9.json', 'free_text_blind_round10.json',
    'corpus_mining.json', 'evidence_map.json',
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
        if len(parts)>2 and parts[1]=='ui_cleanliness_2026-11-13':
            return (len(parts)==3 and p.name in {'review.json','api.json','chrome.json'}) or parts[2] in {'before_release','release_final','interface_release','clean_verified','transfers_release','question_workflow_current','restore','publication_ui','type_release'}
        if len(parts)>1 and parts[1]=='global_research_2026-11-13' and (p.name.startswith('demo') or p.name=='question-desk.png'):
            return False  # Superseded pre-polish recording artifacts stay local.
        return (len(parts) == 2 and p.name in PUBLIC_REPORTS) or parts[1] in {'benchmark','reader_2026-11-06','global_research_2026-11-13','interface_rebuild_2026-11-13','readability_2026-11-13','final_review_2026-11-13','ui_cleanliness_2026-11-13'}
    return parts[0] in {'src','frontend','scripts','benchmark','data','schemas','tests'}
