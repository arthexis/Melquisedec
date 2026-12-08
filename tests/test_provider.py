import json
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from melquisedec import provider

class ProviderTests(unittest.TestCase):
    def test_read_only_declarations(self):
        tools = provider.declarations()
        self.assertEqual(len(tools), 6)
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["inputSchema"]["additionalProperties"])

    def test_no_path_or_rights_arguments(self):
        for args in ({"db": "/tmp/secret"}, {"verified_text_editions": ["spanishdhh"]}):
            with self.assertRaises(ValueError):
                provider.call("translations", args)

    def test_missing_cache_no_write(self):
        with TemporaryDirectory() as tmp, patch.object(provider.liturgy, "cache_dir", return_value=Path(tmp)), patch.object(provider.liturgy, "reference_snapshot", side_effect=OSError("offline")):
            result = provider.cached_plan("2026-11-25")
            self.assertEqual(result["status"], "cache_unavailable")
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def fixture(self, day, stamp):
        return provider.liturgy.normalize({
            "date": day.isoformat(), "calendar": "mexico", "form": "ordinary",
            "celebration": {"title": {"es": "Fixture"}, "color": "green"},
            "season": {"code": "ordinary-time"}, "readings": [
                {"id": "first-reading", "citation": "Rev 22:1-7"},
                {"id": "responsorial-psalm", "citation": "Ps 95:1-2"},
                {"id": "gospel", "citation": "Luke 21:34-36"},
            ],
        }, day, "https://example.org", stamp)

    def test_historical_cache_keeps_references_after_ttl(self):
        stamp = datetime.now(timezone.utc) - timedelta(days=3)
        day = stamp.astimezone(provider.liturgy.TZ).date()
        with TemporaryDirectory() as tmp, patch.object(provider.liturgy, "cache_dir", return_value=Path(tmp)), patch.object(provider.liturgy, "reference_snapshot") as fetch:
            path = Path(tmp) / (day.isoformat() + ".json")
            path.write_text(json.dumps(self.fixture(day, stamp)))
            original = path.read_bytes()
            result = provider.cached_plan(day.isoformat())
            self.assertFalse(result["stale"])
            self.assertEqual(result["selected_form"], "ordinary")
            self.assertEqual(len(result["readings"]), 4 if day.weekday() == 6 else 3)
            self.assertEqual(path.read_bytes(), original)
            fetch.assert_not_called()

    def test_uncached_date_read_only_fallback(self):
        day = date(2026, 11, 30)
        data = self.fixture(day, datetime.now(timezone.utc))
        with TemporaryDirectory() as tmp, patch.object(provider.liturgy, "cache_dir", return_value=Path(tmp)), patch.object(provider.liturgy, "reference_snapshot", return_value=data) as fetch:
            result = provider.cached_plan(day.isoformat(), translation="dhh")
            self.assertEqual(len(result["readings"]), 3)
            self.assertEqual(result["selected_form"], "ordinary")
            self.assertEqual(result["translation_id"], "spanishdhh")
            self.assertEqual(list(Path(tmp).iterdir()), [])
            fetch.assert_called_once_with(day)
            proper = provider.cached_plan(day.isoformat(), form="proper")
            self.assertEqual(proper["status"], "form_unavailable")

    def test_stale_cache_keeps_citations_without_overwrite(self):
        day = provider.liturgy.today()
        stamp = datetime.now(timezone.utc) - timedelta(days=2)
        with TemporaryDirectory() as tmp, patch.object(provider.liturgy, "cache_dir", return_value=Path(tmp)), patch.object(provider.liturgy, "reference_snapshot") as fetch:
            path = Path(tmp) / (day.isoformat() + ".json")
            path.write_text(json.dumps(self.fixture(day, stamp)))
            result = provider.cached_plan(day.isoformat())
            self.assertTrue(result["stale"])
            self.assertEqual(result["status"], "stale")
            self.assertEqual(len(result["readings"]), 4 if day.weekday() == 6 else 3)
            fetch.assert_not_called()

    def test_references_survive_unavailable_bible(self):
        day = date(2026, 11, 28)
        plan = provider.reading_plan(day, self.fixture(day, datetime.now(timezone.utc)))
        with patch.object(provider, "cached_plan", return_value=plan), patch.object(provider, "read_connection", side_effect=OSError("offline")):
            result = provider.call("readings", {"day": day.isoformat()})
        self.assertEqual(len(result["readings"]), 3)
        self.assertEqual(result["status"], "partial")
        self.assertTrue(all("verses" not in r for r in result["readings"]))

    def test_errors_sanitized(self):
        req = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "search", "arguments": {"query": "private"}}}
        with patch.object(provider, "call", side_effect=ValueError("private")):
            reply = provider.response(req)
        self.assertTrue(reply["result"]["isError"])
        self.assertNotIn("private", json.dumps(reply))

class EditionRightsTests(unittest.TestCase):
    def test_same_id_and_source_do_not_authorize_modified_text(self):
        import sqlite3
        from melquisedec.edition_rights import verified_editions, SBLM_SOURCE
        with sqlite3.connect(":memory:") as conn:
            conn.execute("CREATE TABLE translations(id,source_url)")
            conn.execute("CREATE TABLE verses(translation_id,book_id,chapter,verse,text)")
            conn.execute("INSERT INTO translations VALUES (?,?)", ("spablm", SBLM_SOURCE))
            conn.execute("INSERT INTO verses VALUES (?,?,?,?,?)", ("spablm", "GEN", 1, 1, "fixture"))
            self.assertEqual(verified_editions(conn), ())

class PassageTests(unittest.TestCase):
    def test_exact_sequence_required_before_returning_text(self):
        from unittest.mock import Mock
        api = Mock()
        api.text_editions = {"spablm"}
        api.verse.return_value = {"items": [{"book_id": "JHN", "chapter": 1, "verse": 1, "text": "fixture"}], "next_offset": None}
        plan = {"translation_id": "spablm", "status": "available", "readings": [
            {"status": "reference_available", "ranges": [{"book_id": "JHN", "chapter": 1, "first": 1, "last": 2}]}]}
        self.assertEqual(provider.attach_passages(plan, api)["status"], "partial")
        self.assertNotIn("verses", plan["readings"][0])
        plan["readings"][0]["ranges"][0]["last"] = 1
        plan["readings"][0]["status"] = "reference_available"
        self.assertEqual(provider.attach_passages(plan, api)["readings"][0]["status"], "text_available")
