import json
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from melquisedec import hours, provider


class SourceTests(unittest.TestCase):
    day, other = hours.DEMO_DAYS

    def test_origin_and_variant(self):
        for day, variant in ((self.day, 'I'), (self.other, 'II')):
            data = hours.DEMO.resolve(day, 'vespers')
            self.assertEqual(data['status'], 'complete')
            self.assertEqual((data['source'], data['edition'], data['revision']),
                             ('synthetic', 'MX-example', '1'))
            self.assertEqual(data['date'], day.isoformat())
            self.assertEqual(data['hours'][0]['variant'], variant)
        for fields in ({'revision': ' '}, {'dates': (self.day, self.day)}):
            with self.assertRaises(ValueError):
                replace(hours.DEMO, **fields)

    def test_unlisted_date_never_read(self):
        read = Mock()
        source = replace(hours.DEMO, dates=(self.day,), read=read)
        self.assertEqual(source.resolve(self.other)['status'], 'unavailable')
        read.assert_not_called()

    def test_invalid_hidden_entry_and_io(self):
        rows = list(hours.demo_entries(self.day))
        for changes in ({'date': self.other.isoformat()}, {'debug': 'private'},
                        {'blocks': [{'kind': 'example', 'text': 'x', 'raw': 'private'}]}):
            read = Mock(return_value=[dict(rows[0], **changes), *rows[1:]])
            result = replace(hours.DEMO, read=read).resolve(self.day, 'vespers')
            self.assertEqual(result['status'], 'invalid')
            self.assertFalse(result['hours'])
        source = replace(hours.DEMO, read=Mock(side_effect=OSError('private')))
        self.assertEqual(source.resolve(self.day)['status'], 'invalid')

    def test_partial_v1_is_empty_even_for_present_hour(self):
        source = replace(hours.DEMO, read=lambda day: list(hours.demo_entries(day))[:-1])
        for key in ('lauds', 'compline'):
            partial = source.resolve(self.day, key)
            self.assertEqual(partial['status'], 'incomplete')
            self.assertEqual(partial['missing'], ['compline'])
        with patch.object(hours, 'DEMO', source):
            for tool, params, field in (
                ('hours', {'day': self.day.isoformat(), 'hour': 'lauds'}, 'hours'),
                ('hours_coverage', {}, 'dates'),
            ):
                req = {'jsonrpc': '2.0', 'method': 'tools/call', 'id': 1,
                       'params': {'name': tool, 'arguments': dict(params, demo=True)}}
                reply = provider.response(req)['result']
                self.assertFalse(reply['isError'])
                data = json.loads(reply['content'][0]['text'])
                self.assertEqual(data['status'], 'unavailable')
                self.assertEqual(data[field], [])
                self.assertNotIn('edition', data)
                if tool == 'hours':
                    self.assertEqual(data['missing'], list(hours.HOURS))
