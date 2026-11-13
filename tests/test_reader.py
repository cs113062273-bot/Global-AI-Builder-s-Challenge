import json
import unittest
from unittest.mock import patch
import httpx
from src.nlp.reader import propose, validate, endpoint


class GroundingTests(unittest.TestCase):
    def test_unicode_offsets_and_exact_quote(self):
        text = '🌿 Tea is used for sleep, not headache.'
        items, rejected = validate(text, 'claims', {'items': [
            {'sentence_id': 0, 'quote': 'headache', 'assertion': 'NEGATED_USE'}]})
        self.assertFalse(rejected)
        self.assertEqual(text[items[0]['start']:items[0]['end']], 'headache')
        self.assertEqual(items[0]['start'], 29)

    def test_invented_and_ambiguous_quotes_are_rejected(self):
        accepted, rejected = validate('Tea for sleep and sleep.', 'claims', {'items': [
            {'sentence_id': 0, 'quote': 'sleep', 'assertion': 'AFFIRMED_USE_WORDING'},
            {'sentence_id': 0, 'quote': 'cures cancer', 'assertion': 'AFFIRMED_USE_WORDING'},
            {'sentence_id': True, 'quote': 'Tea', 'assertion': 'NOT_ESTABLISHED'},
            {'sentence_id': 0, 'quote': 'Tea', 'assertion': 'SAFE'}]})
        self.assertFalse(accepted)
        self.assertEqual([r['reason'] for r in rejected], ['ambiguous_quote','quote_not_in_source','unknown_sentence','invalid_label'])

    def test_pico_does_not_fill_missing_fields(self):
        items, _ = validate('Twenty adults received a blend.', 'pico', {'items': [
            {'sentence_id': 0, 'quote': 'a blend', 'field': 'intervention'}]})
        self.assertEqual([i['field'] for i in items], ['intervention'])

    def test_no_cloud_or_redirect_credentials(self):
        for url in ['https://example.org', 'http://127.0.0.1@evil.org', 'http://localhost/path', 'http://localhost?x=1']:
            with self.subTest(url=url), patch.dict('os.environ', {'LOCAL_MODEL_URL': url}):
                with self.assertRaises(ValueError):
                    endpoint()

    def test_real_adapter_contract_and_partial_rejection(self):
        def respond(request):
            body = json.loads(request.content)
            self.assertEqual(body['temperature'], 0)
            self.assertEqual(body['response_format']['type'], 'json_schema')
            return httpx.Response(200, json={'choices':[{'message':{'content':json.dumps({'items':[
                {'sentence_id':0,'quote':'sleep','assertion':'NEGATED_USE'},
                {'sentence_id':0,'quote':'invented','assertion':'AFFIRMED_USE_WORDING'}]})}}]})
        result = propose('Not used for sleep.', 'claims', transport=httpx.MockTransport(respond))
        self.assertEqual(len(result['items']), 1)
        self.assertEqual(len(result['rejected']), 1)
        self.assertEqual(result['items'][0]['semantic_status'], 'NEEDS_READER_REVIEW')

    def test_malformed_or_oversized_output(self):
        for payload in [[], {'items':'bad'}, {'items':[], 'extra':1}, {'items':[{}]*41}]:
            with self.assertRaises(ValueError):
                validate('source', 'claims', payload)


if __name__ == '__main__':
    unittest.main()
