import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import date
from unittest.mock import patch

from melquisedec import cli, hours


class HoursTests(unittest.TestCase):
    def run_cli(self, *args, code=0):
        out = io.StringIO()
        with patch('sys.argv', ['melquisedec', 'hours', *args]), redirect_stdout(out):
            self.assertEqual(cli.main(), code)
        return json.loads(out.getvalue())

    @patch('melquisedec.cli.liturgy.get', side_effect=AssertionError)
    def test_disabled(self, get):
        result = self.run_cli('date', '2026-12-24', code=1)
        self.assertEqual(result['status'], 'provider_disabled')
        self.assertEqual(result['hours'], [])
        self.assertIsNone(result['source'])
        self.assertEqual(self.run_cli('coverage', code=1)['dates'], [])

    def test_coverage(self):
        result = self.run_cli('coverage', '--demo')
        self.assertEqual(result['dates'], ['2026-12-24', '2026-12-25'])
        self.assertEqual(result['source'], 'synthetic')
        result = self.run_cli('date', '2026-12-23', '--demo', code=1)
        self.assertEqual(result['status'], 'unavailable')
        self.assertEqual(result['hours'], [])

    @patch('melquisedec.cli.liturgy.today', return_value=date(2026, 12, 24))
    def test_local_today(self, today):
        result = self.run_cli('today', '--demo')
        today.assert_called_once_with()
        self.assertEqual(result['status'], 'synthetic')
        self.assertEqual([h['hour'] for h in result['hours']], list(hours.HOURS))
        self.assertEqual(result['hours'][6]['variant'], 'I')
        self.assertEqual(result['missing'], [])

    def test_selected(self):
        result = self.run_cli('date', '2026-12-25', 'vespers', '--demo')
        self.assertEqual(len(result['hours']), 1)
        self.assertEqual(result['hours'][0]['variant'], 'II')
        self.assertEqual(result['missing'], [])

    def test_arguments(self):
        for args in [('date', '2026-02-29'), ('date', '20261224'), ('today', 'bad')]:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                self.run_cli(*args)
            self.assertEqual(error.exception.code, 2)

    def test_partial_and_invalid(self):
        day = hours.DEMO_DAYS[0]
        entries = list(hours.demo_entries(day))
        self.assertEqual(hours.project(day, entries[:-1])['missing'], ['compline'])
        for change in ({'date': '2026-12-25'}, {'hour': 'lauds'},
                       {'hour': 'bad'}, {'variant': 'II'}, {'blocks': []},
                       {'blocks': [{'kind': 'example', 'text': ' '}]}):
            with self.assertRaises(ValueError):
                hours.project(day, [dict(entries[0], **change), *entries[1:]], 'vespers')
