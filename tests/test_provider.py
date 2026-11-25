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
