import json
import unittest
from datetime import date

from melquisedec.read_api import reading_plan, translation_id


class ReadingPlanTests(unittest.TestCase):
    day = date(2026, 11, 24)

    def fixture(self):
        return {
            "date": self.day.isoformat(), "calendar": "mexico",
            "celebration": {"title": {"es": "Fixture"}},
            "color": "red", "coverage": {"completeness": "partial"},
            "readings": {
                "first": {"citation": "Tobías 1,1", "text": "MUST NOT LEAK"},
                "psalm": {"citation": "Sal 1,1-2", "text": "MUST NOT LEAK"},
                "gospel": {"citation": "Juan 1,1"},
            },
            "sources": [{"name": "fixture", "url": "https://example.org", "text": "MUST NOT LEAK"}],
            "stale": False,
        }

    def test_metadata_only_and_dhh_alias(self):
        result = reading_plan(self.day, self.fixture(), translation="DHH")
        self.assertEqual(result["translation_id"], "spanishdhh")
        self.assertEqual(result["selected_form"], "ordinary")
        self.assertEqual(result["readings"][0]["segments"], ["TOB 1:1"])
        self.assertNotIn("MUST NOT LEAK", json.dumps(result))
        self.assertEqual(result["status"], "available")

    def test_missing_citation_and_incomplete_range(self):
        data = self.fixture()
        data["readings"]["first"] = None
        data["readings"]["psalm"] = {"citation": "Lc 1"}
        result = reading_plan(self.day, data)
        self.assertEqual(result["status"], "partial")
        self.assertEqual([r["status"] for r in result["readings"]], [
            "reference_unavailable", "unverified", "reference_available"])

    def test_stale_calendar_only_and_proper_unavailable(self):
        data = self.fixture()
        data["stale"] = True
        self.assertEqual(reading_plan(self.day, data)["status"], "stale")
        data["stale"] = False
        data["coverage"]["completeness"] = "calendar_only"
        self.assertEqual(reading_plan(self.day, data)["status"], "calendar_only")
        data["coverage"]["completeness"] = "partial"
        self.assertEqual(reading_plan(self.day, data, form="proper")["status"], "form_unavailable")

    def test_proper_psalm_versification_not_assumed(self):
        data = self.fixture()
        data["official_metadata"] = {
            "verified_date": self.day.isoformat(), "readings_form": "proper",
            "readings": data["readings"],
        }
        result = reading_plan(self.day, data, form="proper", translation="spablm")
        self.assertEqual(result["selected_form"], "proper")
        self.assertEqual(result["translation_id"], "spablm")
        self.assertEqual(result["readings"][1]["status"], "unverified")

    def test_reject_invalid_parameters(self):
        with self.assertRaisesRegex(ValueError, "calendar_mismatch"):
            reading_plan(date(2026, 11, 25), self.fixture())
        with self.assertRaisesRegex(ValueError, "invalid_form"):
            reading_plan(self.day, self.fixture(), form="other")
        with self.assertRaisesRegex(ValueError, "invalid_translation"):
            translation_id("../../private")
