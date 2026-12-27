import json
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from melquisedec.hours_audit import START, DAY, audit, demo


class AuditTests(unittest.TestCase):
    def test_window(self):
        report = audit(demo())
        self.assertEqual((report['days'], report['expected_slots']), (2191, 17528))
        self.assertEqual((report['complete_days'], report['empty_days']), (2, 2189))
        self.assertEqual(report['vespers'], {'I': 1, 'II': 1, 'unspecified': 0})
        self.assertEqual(report['hours']['lauds']['missing_ranges'],
                         [['2023-12-03', '2026-12-23'], ['2026-12-26', '2029-12-01']])

    def test_partial_unordered(self):
        rows = [dict(date=(START + i * DAY).isoformat(), hour='lauds', variant=None)
                for i in (2, 0)]
        result = audit(rows, end=START + 2 * DAY)
        self.assertEqual(result['empty_days'], 1)
        self.assertEqual(result['complete_days'], 0)
        self.assertEqual(result['hours']['lauds']['missing_ranges'],
                         [['2023-12-04', '2023-12-04']])

    def test_invalid(self):
        row = next(demo())
        for change in ({}, {'hour': 'unknown'}, {'variant': 'I'}, {'date': '2023-12-02'},
                       {'date': '20231203'}, {'text': 'private'}, {'date': None}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit([row, dict(row, **change)])

    def test_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'inventory.jsonl'
            cmd = [sys.executable, '-m', 'melquisedec.hours_audit', '--metadata', str(path)]
            path.write_text(json.dumps(next(demo())))
            result = subprocess.run(cmd, capture_output=True, check=True)
            self.assertEqual(json.loads(result.stdout)['present_slots'], 1)
            path.write_text('{"date":"private","date":"2023-12-03","hour":"lauds","variant":null}')
            result = subprocess.run(cmd, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stdout)
            self.assertNotIn(b'private', result.stderr)
