import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from public_source import is_public


class PublicationBoundaryTests(unittest.TestCase):
    def test_private_materials_do_not_enter_public_package(self):
        for path in ['Claude prompt.md','Private planning prompt.md','FINAL_AUDIT.md','docs/CLAUDE_REVIEW.md',
                     'docs/global_product_audit_2026-11-05.md','data/private/abstracts.json',
                     '.cache/foliatrace.sqlite','reports/local/demo.webm','models/model.onnx',
                     'reports/global_challenge_2026-11-05/screens/phone-light-case.png',
                     'reports/global_research_2026-11-13/demo_capture.json',
                     'reports/global_research_2026-11-13/screens/demo-ranking.png']:
            with self.subTest(path=path):
                self.assertFalse(is_public(path))

    def test_runnable_source_and_new_evidence_are_public(self):
        for path in ['README.md','src/nlp/reader.py','frontend/app.js','scripts/setup_reader.py',
                     'docs/reader.md','docs/student_feedback.md','tests/test_reader.py',
                     'data/reader_model.lock.json','data/demo/papers.json',
                     'reports/reader_2026-11-06/topic_first_run_v2.json',
                     'frontend/question-desk.js','docs/question_search.md',
                     'reports/global_research_2026-11-13/polish/browser.json']:
            self.assertTrue(is_public(path))
