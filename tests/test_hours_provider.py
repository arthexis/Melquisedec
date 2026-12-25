import json
import unittest
from unittest.mock import patch

from melquisedec import provider


def invoke(name, **args):
    reply = provider.response({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": name, "arguments": args}})["result"]
    return reply["isError"], json.loads(reply["content"][0]["text"])


class HoursProviderTests(unittest.TestCase):
    @patch.object(provider, "read_connection", side_effect=AssertionError)
    @patch.object(provider.liturgy, "get", side_effect=AssertionError)
    def test_closed(self, get, db):
        for name in ("hours", "hours_coverage"):
            error, result = invoke(name)
            self.assertFalse(error)
            self.assertEqual(result["schema_version"], 1)
            self.assertEqual(result["status"], "provider_disabled")
            self.assertIsNone(result["source"])
            self.assertFalse(result["hours" if name == "hours" else "dates"])

    def test_explicit_demo(self):
        _, coverage = invoke("hours_coverage", demo=True)
        self.assertEqual(len(coverage["hour_ids"]), 8)
        for day, variant in zip(coverage["dates"], ("I", "II"), strict=True):
            error, result = invoke("hours", day=day, hour="vespers", demo=True)
            self.assertFalse(error)
            self.assertEqual(result["source"], "synthetic")
            self.assertEqual(result["hours"][0]["variant"], variant)
        self.assertEqual(invoke("hours", day="2027-01-01", demo=True)[1]["status"], "unavailable")

    def test_reject(self):
        for args in ({"demo": 1}, {"demo": "true"}, {"day": None}, {"hour": None},
                     {"hour": "mass"}, {"day": "2026-02-29"}, {"url": "https://example.org"}):
            self.assertEqual(invoke("hours", **args), (True, {"code": "invalid_arguments"}))
        self.assertTrue(invoke("hours_coverage", day="2026-12-24")[0])
