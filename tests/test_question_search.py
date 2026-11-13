import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

from src.evidence.question_search import compare_question
from src.retrieval.index import LiteratureIndex
from src.common import digest
from src.pipeline import Pipeline
from src.ingestion.client import ScientificClient


class QuestionSearchTests(unittest.TestCase):
    def setUp(self):
        self.taxa = [{'id': 'a', 'name': 'Matricaria chamomilla', 'aliases': []},
                     {'id': 'b', 'name': 'Chamaemelum nobile', 'aliases': []}]
        self.papers = [
            {'id': 'german', 'title': 'Matricaria chamomilla', 'abstract': 'Sleep experiment.', 'year': 2020},
            {'id': 'roman', 'title': 'Chamaemelum nobile', 'abstract': 'Cosmetic experiment.'},
            {'id': 'both', 'title': 'Matricaria chamomilla and Chamaemelum nobile', 'abstract': 'A comparison.'},
            {'id': 'missing', 'title': 'Matricaria chamomilla', 'abstract': ''},
            {'id': 'other', 'title': 'An unrelated paper', 'abstract': 'sleep sleep sleep'},
        ]
        self.index = LiteratureIndex(self.papers, self.taxa)

    def test_species_pools_are_separate_and_shared_names_are_explicit(self):
        with patch.object(self.index.reranker, 'score', side_effect=lambda q, docs: np.arange(len(docs))):
            r = compare_question(self.index, self.taxa, 'Does it help with sleep?')
        a, b = r['branches']
        self.assertEqual(set(a['pool_ids']), {'german', 'both'})
        self.assertEqual(set(b['pool_ids']), {'roman', 'both'})
        self.assertEqual(r['shared_pool_ids'], ['both'])
        self.assertEqual(a['missing_abstract_records'], 1)
        shared = next(p for p in a['ai'] if p['id'] == 'both')
        self.assertEqual({t['id'] for t in shared['named_candidates']}, {'a', 'b'})
        self.assertEqual(set(a['pool_ids']), set(a['ai_ranked_ids']))
        for branch in r['branches']:
            for paper in branch['ai']:
                self.assertEqual(paper['review_status'], 'UNREVIEWED_READING_CANDIDATE')
                self.assertEqual(paper['abstract'], next(p['abstract'] for p in self.papers if p['id'] == paper['id']))

    def test_model_failure_preserves_keyword_list(self):
        with patch.object(self.index.reranker, 'score', side_effect=RuntimeError('missing')):
            r = compare_question(self.index, self.taxa[:1], 'What was investigated?')
        b = r['branches'][0]
        self.assertEqual(b['ai_status'], 'UNAVAILABLE')
        self.assertEqual(len(b['keyword']), 2)
        self.assertFalse(b['ai'])

    def test_empty_scope_is_not_inferred_as_negative_evidence(self):
        with patch.object(self.index.reranker, 'score') as model:
            r = compare_question(self.index, [{'id': 'c', 'name': 'Absentia ficticia', 'aliases': []}], 'What does the literature show?')
        self.assertEqual(r['branches'][0]['ai_status'], 'NO_ABSTRACTS')
        self.assertFalse(r['branches'][0]['keyword'])
        model.assert_not_called()

    def test_nonfinite_or_wrong_size_model_outputs_are_not_published(self):
        for values in [[float('nan'), 0], [1]]:
            with self.subTest(values=values), patch.object(self.index.reranker, 'score', return_value=values):
                b = compare_question(self.index, self.taxa[:1], 'What was investigated?')['branches'][0]
                self.assertEqual(b['ai_status'], 'UNAVAILABLE')
                self.assertFalse(b['ai'])
                self.assertTrue(b['keyword'])

    def test_pool_cap_is_shared_and_reported(self):
        papers = [{'id': str(i), 'title': 'Matricaria chamomilla', 'abstract': 'Example.'} for i in range(67)]
        index = LiteratureIndex(papers, self.taxa)
        with patch.object(index.reranker, 'score', side_effect=lambda q, d: np.zeros(len(d))):
            b = compare_question(index, self.taxa[:1], 'What was investigated?')['branches'][0]
        self.assertEqual(b['available_abstracts'], 67)
        self.assertEqual(len(b['pool_ids']), 60)
        self.assertEqual(set(b['pool_ids']), set(b['ai_ranked_ids']))
        self.assertTrue(b['pool_truncated'])

    def test_input_bounds_and_duplicate_hypotheses(self):
        for taxa, question in [(self.taxa, '  x  '), ([], 'valid question'),
                                (self.taxa[:1] * 2, 'valid question'), (self.taxa, 'x' * 501)]:
            with self.assertRaises(ValueError):
                compare_question(self.index, taxa, question)

    def test_ties_and_fingerprints_repeat(self):
        with patch.object(self.index.reranker, 'score', return_value=[0, 0]):
            a = compare_question(self.index, self.taxa[:1], 'What was investigated?')
            b = compare_question(self.index, self.taxa[:1], 'What was investigated?')
        self.assertEqual(a['branches'], b['branches'])

    def test_common_name_lead_never_becomes_species_evidence(self):
        self.taxa[0]['aliases'] = [{'name': 'chamomile', 'kind': 'VERNACULAR', 'lang': 'en'}]
        index = LiteratureIndex([{'id': 'common', 'title': 'Chamomile and sleep', 'abstract': 'A study of chamomile.'}], self.taxa)
        with patch.object(index.reranker, 'score', return_value=[1]):
            b = compare_question(index, self.taxa[:1], 'Does it help people sleep?')['branches'][0]
        self.assertFalse(b['ai'])
        lead = b['unconfirmed_name_leads']['ai'][0]
        self.assertEqual(lead['id'], 'common')
        self.assertEqual(lead['identity_scope'], 'COMMON_NAME_ONLY_IDENTITY_UNCONFIRMED')

    def test_public_mode_does_not_read_private_abstract_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / 'data'; data.mkdir()
            cache = root / '.cache/literature'; cache.mkdir(parents=True)
            snapshot = data / 'papers_pubmed.json'
            snapshot.write_text(json.dumps({'papers': [{'id': 'PMID1', 'pmid': '1'}], 'searches': []}), encoding='utf-8')
            (data / 'pubmed.lock.json').write_text(json.dumps({'sha256': digest(snapshot.read_bytes())}), encoding='utf-8')
            (cache / 'pubmed_abstracts.json').write_text(json.dumps({'1': 'Private test cache text.'}), encoding='utf-8')
            snapshots = []
            with patch('src.pipeline.ROOT', root):
                for public_only in [True, False]:
                    p = object.__new__(Pipeline)
                    p.public_only = public_only; p.snapshot = 'baseline'; p.papers = []
                    p.load_pubmed(data)
                    self.assertEqual(p.papers[0]['abstract'], '' if public_only else 'Private test cache text.')
                    snapshots.append(p.snapshot)
            self.assertNotEqual(*snapshots)

    def test_disabled_scientific_client_cannot_reintroduce_cached_abstracts(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            url = 'https://eutils.ncbi.nlm.nih.gov/test'
            body = 'Private cached response'
            (cache / (digest(url) + '.json')).write_text(json.dumps({'body': body, 'sha256': digest(body), 'metadata': {}}), encoding='utf-8')
            client = ScientificClient(cache=cache, offline=True, enabled=False)
            with self.assertRaisesRegex(RuntimeError, 'only bundled records'):
                client.get(url)
            self.assertEqual(client.stats['hits'], 0)
            self.assertEqual(client.stats['requests'], 0)

    def test_low_relevance_is_a_warning_not_a_hidden_filter(self):
        with patch.object(self.index.reranker, 'score', return_value=[-8, -9]):
            b = compare_question(self.index, self.taxa[:1], 'How do I repair a car engine?')['branches'][0]
        self.assertTrue(b['low_relevance_warning'])
        self.assertEqual(set(b['ai_ranked_ids']), set(b['pool_ids']))
        self.assertEqual(len(b['ai']), 2)


if __name__ == '__main__':
    unittest.main()
