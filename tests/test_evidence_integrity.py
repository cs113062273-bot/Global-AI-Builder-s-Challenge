import copy
import unittest
from unittest.mock import patch

from src.evidence.question_provenance import grounded_span, validate_checks, anchor_legacy_outcome
from src.evidence.comparability import check_identity, check_comparator, comparability, gate_relation
from src.evidence.classify import classify_study, relation_to_claim
from src.evidence.integrity import publication_excluded
from src.evidence.question_search import compare_question
from src.retrieval.index import LiteratureIndex
from src.api.contracts import AnalysisRecord


class EvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.taxon = {'id': 'a', 'name': 'Matricaria chamomilla', 'aliases': []}
        self.paper = {'id': 'p', 'title': 'Matricaria chamomilla trial',
                      'abstract': 'Methods: Twenty patients received extract or placebo. Results: Pain was significantly reduced compared with placebo.',
                      'url': 'https://example.org/p', 'licence': 'CC BY', 'publication_types': ['Clinical Trial'],
                      'methods_contexts': [{'id': 'm', 'paper_id': 'p', 'source_kind': 'FULL_TEXT_METHODS', 'text': 'Patients with uncontrolled diabetes were enrolled.', 'url': 'https://example.org/p/m', 'licence': 'CC BY'}]}
        self.span = {'text': 'Twenty patients', 'start': 9, 'end': 24}

    def test_singleton_and_list_quotes_are_both_validated(self):
        for shape in ('span', 'spans'):
            for change in ({'text': 'Invented quote'}, {'start': True}, {'end': -1}, {'url': 'https://wrong.example'}, {'licence': 'Wrong'}, {'source_kind': 'PUBLICATION_TITLE'}):
                with self.subTest(shape=shape, change=change):
                    span = {**self.span, **change}
                    check = {shape: span if shape == 'span' else [span]}
                    with self.assertRaises(ValueError):
                        validate_checks(self.paper, {'checks': [check]})
        validate_checks(self.paper, {'checks': [{'span': self.span, 'spans': [self.span]}]})
        with self.assertRaises(ValueError):
            validate_checks(self.paper, {'checks': [{'span': self.span, 'spans': [{**self.span, 'text': 'fake'}]}]})

    def test_methods_quote_ownership_kind_and_provenance(self):
        span = {'text': 'Patients', 'start': 0, 'end': 8, 'source_kind': 'FULL_TEXT_METHODS', 'source_id': 'm'}
        self.assertEqual(grounded_span(self.paper, span)['url'], 'https://example.org/p/m')
        for mutation in ('owner', 'duplicate', 'kind'):
            paper = copy.deepcopy(self.paper)
            if mutation == 'owner': paper['methods_contexts'][0]['paper_id'] = 'other'
            if mutation == 'duplicate': paper['methods_contexts'] *= 2
            if mutation == 'kind': paper['methods_contexts'][0]['source_kind'] = 'FULL_TEXT_METHODS_TABLE'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): grounded_span(paper, span)

    def test_api_contract_checks_all_quote_shapes(self):
        record = dict(run_id='a'*24, created_at='2026-11-13', pipeline_version='test', snapshot_sha256='b'*64, code_fingerprint='test', model_fingerprint='test', source={}, input='', mentions=[], historical_claims=[], resolutions=[], conditions=[], conflicts=[], blocked_citations=[], cache_hit=False, limitations=[], configuration={}, models={}, graph={'nodes': [], 'edges': []}, performance={}, evidence=[{'identity_qualifier': 'CONDITIONAL_ON_CANDIDATE_IDENTITY', 'paper': self.paper, 'study': {}, 'relation': {'relation': 'INSUFFICIENT', 'supporting_text': None, 'rationale': 'fixture', 'directness': 'ABSTRACT_ONLY'}, 'citation': {'status': 'ACCEPTED'}, 'comparability': {'checks': [{'span': self.span, 'spans': [self.span]}]}}])
        AnalysisRecord.model_validate(record)
        for key in ('span', 'spans'):
            bad=copy.deepcopy(record)
            bad['evidence'][0]['comparability']['checks'][0][key] = {'text': 'fake', 'start': 0, 'end': 4} if key == 'span' else [{'text': 'fake', 'start': 0, 'end': 4}]
            with self.subTest(key=key), self.assertRaises(ValueError): AnalysisRecord.model_validate(bad)
        bad=copy.deepcopy(record)
        bad['evidence'][0]['study']['pico_source_spans']={'population': {**self.span, 'start': True}}
        with self.assertRaises(ValueError): AnalysisRecord.model_validate(bad)

    def test_legacy_outcome_adds_only_unambiguous_offsets(self):
        e = {'paper': self.paper, 'relation': {}, 'comparability': {'checks': [{'check': 'outcome', 'status': 'PARTIAL', 'span': {'text': 'Twenty patients'}}]}}
        anchor_legacy_outcome(e)
        self.assertEqual(e['comparability']['checks'][0]['span']['start'], 9)
        self.assertEqual(e['comparability']['checks'][0]['status'], 'PARTIAL')
        e['paper'] = {**self.paper, 'abstract': 'Pain. Pain.'}
        e['comparability']['checks'][0]['span'] = {'text': 'Pain.'}
        anchor_legacy_outcome(e)
        self.assertIsNone(e['comparability']['checks'][0]['span'])
        self.assertEqual(e['comparability']['checks'][0]['legacy_unanchored_text'], 'Pain.')

    def test_missing_species_is_unknown_and_still_withholds_direction(self):
        paper = {**self.paper, 'title': 'Chamomile trial'}
        check = check_identity(paper, self.taxon, 'COMMON_NAME')
        self.assertEqual(check['status'], 'UNKNOWN')
        from src.evidence.comparability import summarize
        self.assertEqual(gate_relation({'relation': 'SUPPORTS'}, summarize([check]))['relation'], 'INSUFFICIENT')

    def test_uncontrolled_disease_is_not_uncontrolled_design(self):
        self.assertEqual(check_comparator({'pico_source_spans': {}}, self.paper)['status'], 'UNKNOWN')

    def test_explicit_design_in_title_methods_or_abstract_is_blocking(self):
        for location in ('title', 'methods', 'abstract'):
            for phrase in ('single-arm', 'uncontrolled clinical trial', 'without a control group'):
                p = copy.deepcopy(self.paper); p['methods_contexts'] = []
                if location == 'title': p['title'] = phrase
                elif location == 'abstract': p['abstract'] = 'Background: Uncontrolled diabetes. Methods: This was ' + phrase + '. Results: Pain improved.'
                else: p['methods_contexts'] = [{**self.paper['methods_contexts'][0], 'text': 'This was ' + phrase + '.'}]
                with self.subTest(location=location, phrase=phrase):
                    c = check_comparator({'types': ['CLINICAL_TRIAL'], 'pico_source_spans': {}}, p)
                    self.assertEqual(c['status'], 'FAIL')
                    grounded_span(p, c['span'])

    def test_review_title_and_background_are_not_primary_design(self):
        p = {**self.paper, 'title': 'A review of single-arm studies', 'methods_contexts': []}
        self.assertEqual(check_comparator({'types': ['SYSTEMATIC_REVIEW'], 'pico_source_spans': {}}, p)['status'], 'UNKNOWN')
        p = {**p, 'title': 'Trial', 'abstract': 'Background: Prior single-arm studies. Methods: Patients received placebo.'}
        self.assertEqual(check_comparator({'types': ['CLINICAL_TRIAL'], 'pico_source_spans': {}}, p)['status'], 'UNKNOWN')

    def test_real_producers_supply_grounded_outcome_and_all_other_quotes(self):
        study = classify_study(self.paper)
        relation = relation_to_claim(self.paper, self.taxon, 'pain', study, taxon_match='SCIENTIFIC_NAME')
        screening = comparability(self.paper, self.taxon, 'pain', study, relation, 'SCIENTIFIC_NAME', [])
        validate_checks(self.paper, screening)
        outcome = next(c for c in screening['checks'] if c['check'] == 'outcome')
        self.assertEqual(outcome['span']['source_kind'], 'PUBLICATION_ABSTRACT')

    def test_retracted_and_withdrawn_records_never_enter_either_queue(self):
        self.taxon['aliases'] = [{'name': 'chamomile', 'kind': 'VERNACULAR', 'lang': 'en'}]
        papers = [{'id': 'active', 'title': self.taxon['name'], 'abstract': 'Sleep study.'},
                  {'id': 'retracted', 'title': self.taxon['name'], 'abstract': 'Sleep study.', 'retracted': True},
                  {'id': 'withdrawn', 'title': self.taxon['name'], 'abstract': 'Sleep study.'},
                  {'id': 'common', 'title': 'Chamomile study', 'abstract': 'Sleep study.', 'source_id': 'revoked-source'}]
        index = LiteratureIndex(papers, [self.taxon])
        with patch.object(index.reranker, 'score', side_effect=lambda q, docs: [0] * len(docs)):
            result = compare_question(index, [self.taxon], 'Does it help sleep?', withdrawn={'withdrawn', 'revoked-source'})
        b = result['branches'][0]
        self.assertEqual(b['pool_ids'], ['active'])
        self.assertEqual(b['ai_ranked_ids'], ['active'])
        self.assertFalse(b['unconfirmed_name_leads']['pool_ids'])
        self.assertEqual(result['publication_status']['excluded_ids'], ['common', 'retracted', 'withdrawn'])
        for key, value in [('id', 'withdrawn'), ('source_id', 'withdrawn'), ('doi', 'withdrawn'), ('pmid', '123')]:
            self.assertTrue(publication_excluded({key: value}, {'withdrawn', 'PMID123'}))


if __name__ == '__main__': unittest.main()
