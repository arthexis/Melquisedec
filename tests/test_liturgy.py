import copy
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo
from melquisedec import liturgy

DAY = date(2026, 11, 21)
NOW = datetime(2026, 11, 20, 22, tzinfo=timezone.utc)
RAW = {'date': DAY.isoformat(), 'calendar': 'mexico', 'form': 'ordinary', 'celebration': {'title': {'es': 'Memoria'}, 'rank': {'code': 'memorial'}, 'color': 'white'}, 'season': {'code': 'ordinary-time'}, 'alternatives': [], 'readings': [{'id': 'first-reading', 'citation': 'Rev 11:4-12'}, {'id': 'responsorial-psalm', 'citation': 'Ps 144:1'}, {'id': 'gospel', 'citation': 'Luke 20:27-40'}]}

class LiturgyTest(unittest.TestCase):
    def test_weekday_no_second_and_missing_prayers(self):
        result = liturgy.normalize(RAW, DAY, 'https://example.org', NOW)
        self.assertIsNone(result['readings']['second'])
        self.assertTrue(all(value is None for value in result['mass_prayers'].values()))
        self.assertIsNone(result['psalm_response'])

    def test_solemnity_and_alternatives(self):
        raw = copy.deepcopy(RAW)
        raw['celebration']['rank']['code'] = 'solemnity'
        raw['readings'].append({'id': 'second-reading', 'citation': '1 Cor 15:20-26'})
        raw['alternatives'] = [{'title': 'Alternative'}]
        result = liturgy.normalize(raw, DAY, 'https://example.org', NOW)
        self.assertEqual(result['readings']['second']['citation'], '1 Cor 15:20-26')
        self.assertEqual(result['alternatives'], raw['alternatives'])
        self.assertTrue(any('alternativas' in x for x in result['warnings']))

    def test_cache_refresh_and_failure_preserve_last_good(self):
        with tempfile.TemporaryDirectory() as directory, patch('melquisedec.liturgy.time.sleep'):
            first = liturgy.get(DAY, directory=directory, fetcher=lambda _: RAW, now=NOW)
            def fail(_):
                raise OSError('offline')
            self.assertEqual(first, liturgy.get(DAY, directory=directory, fetcher=fail, now=NOW))
            self.assertEqual(first, liturgy.get(DAY, directory=directory, fetcher=fail, now=NOW + timedelta(days=2)))
            stale = liturgy.get(DAY, refresh=True, directory=directory, fetcher=fail, now=NOW + timedelta(days=2))
            self.assertTrue(stale['stale'])
            self.assertFalse(liturgy.get(DAY, directory=directory, fetcher=fail, now=NOW)['stale'])
            self.assertTrue(liturgy.get(DAY, refresh=True, directory=directory, fetcher=fail, now=NOW)['stale'])

    def test_invalid_response_and_no_cache_fail(self):
        with tempfile.TemporaryDirectory() as directory, patch('melquisedec.liturgy.time.sleep'):
            with self.assertRaises(RuntimeError):
                liturgy.get(DAY, directory=directory, fetcher=lambda _: {}, now=NOW)
        with self.assertRaises(ValueError):
            liturgy.get(date(2025, 1, 1))

    def test_timezone_boundary(self):
        instant = datetime(2026, 11, 21, 3, tzinfo=timezone.utc)
        self.assertEqual(instant.astimezone(ZoneInfo('America/Monterrey')).date(), DAY - timedelta(days=1))

    def test_duplicate_option_does_not_silently_choose(self):
        raw = copy.deepcopy(RAW)
        raw['readings'].append({'id': 'first-reading', 'citation': 'Another'})
        with self.assertRaises(ValueError):
            liturgy.normalize(raw, DAY, 'https://example.org', NOW)

    def test_reference_snapshot_fixed_source_and_no_write(self):
        import json
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps(RAW).encode()
        opener = Mock()
        opener.open.return_value = response
        with patch.object(liturgy, 'build_opener', return_value=opener):
            result = liturgy.reference_snapshot(DAY)
        self.assertEqual(result['date'], DAY.isoformat())
        self.assertEqual(result['sources'][0]['url'], f'{liturgy.BASE}/2026/{DAY.isoformat()}.json')
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, result['sources'][0]['url'])
        self.assertEqual(opener.open.call_args.kwargs['timeout'], 3)
        response.read.assert_called_once_with(256 * 1024 + 1)
        response.read.return_value = b'x' * (256 * 1024 + 1)
        with patch.object(liturgy, 'build_opener', return_value=opener):
            with self.assertRaises(ValueError):
                liturgy.reference_snapshot(DAY)
            with self.assertRaises(ValueError):
                liturgy.reference_snapshot(date(2028, 1, 1))
