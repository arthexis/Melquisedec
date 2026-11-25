import json
import unittest
from datetime import date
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
        with TemporaryDirectory() as tmp, patch.object(provider.liturgy, "cache_dir", return_value=Path(tmp)):
            result = provider.cached_plan("2026-11-25")
            self.assertEqual(result["status"], "cache_unavailable")
            self.assertEqual(list(Path(tmp).iterdir()), [])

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
