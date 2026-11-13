import copy
import unittest

from src.evidence.readings import active_reading_sets
from src.retrieval.index import LiteratureIndex


class PublicationPolicyTests(unittest.TestCase):
    def test_exclusion_precedes_main_retrieval_limit_and_matching(self):
        taxon = {'id': 'a', 'name': 'Matricaria chamomilla', 'aliases': []}
        papers = [{'id': 'retracted', 'title': 'Matricaria chamomilla sleep sleep',
                   'abstract': 'Sleep study.', 'retracted': True},
                  {'id': 'withdrawn', 'title': 'Matricaria chamomilla sleep sleep',
                   'abstract': 'Sleep study.', 'doi': '10.123/example'},
                  {'id': 'active', 'title': 'Matricaria chamomilla sleep',
                   'abstract': 'A study.'}]
        index = LiteratureIndex(papers, [taxon])
        for operation in [lambda: index.matching(taxon, 'condition:sleep', withdrawn={'10.123/example'}),
                          lambda: index.search(taxon, 'condition:sleep', method='bm25', limit=1, withdrawn={'10.123/example'})]:
            self.assertEqual([r['paper']['id'] for r in operation()], ['active'])

    def test_curated_readings_honor_current_flags_and_preserve_original(self):
        rows = [{'id': 'set', 'taxon_ids': ['a'], 'condition_ids': ['sleep'],
                 'studies': [{'publication': {'id': 'p', 'pmid': '123'}},
                             {'publication': {'id': 'q', 'doi': '10.123/withdrawn'}},
                             {'publication': {'id': 'active'}}]}]
        original = copy.deepcopy(rows)
        result = active_reading_sets(rows, ['a'], ['sleep'], {'10.123/withdrawn'},
                                     publications={'p': {'id': 'p', 'retracted': True}})
        self.assertEqual([s['publication']['id'] for s in result[0]['studies']], ['active'])
        self.assertEqual(rows, original)


if __name__ == '__main__':
    unittest.main()
