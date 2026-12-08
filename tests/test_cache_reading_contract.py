import copy
import io
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from melquisedec import cache_contract, daily_text, extended, liturgy, provider
from melquisedec.dhh_links import dhh_passages
from melquisedec.read_api import reading_plan

NOW = datetime(2027, 12, 31, 18, tzinfo=timezone.utc)
DAY = date(2027, 12, 31)

def raw(day=DAY, rank="weekday"):
    return {"date": day.isoformat(), "calendar": "mexico", "form": "ordinary",
            "celebration": {"title": {"es": "Fixture"}, "rank": {"code": rank}},
            "season": {"code": "fixture"}, "readings": [
                {"id": "first-reading", "citation": "Rev 1:1"},
                {"id": "responsorial-psalm", "citation": "Ps 1:1"},
                {"id": "gospel", "citation": "Luke 1:1"}]}

def snapshot(day=DAY, now=NOW, rank="weekday"):
    return liturgy.normalize(raw(day, rank), day, "https://example.org", now)

def calendar(day):
    return {"date": day.isoformat(), "calendar": "mexico",
            "primary": {"name": "Fixture", "rank": "SOLEMNITY"}}

class CacheContractTests(unittest.TestCase):
    def test_reject_corruption_and_never_return_it_as_last_good(self):
        with TemporaryDirectory() as folder, patch.object(liturgy.time, "sleep"):
            path = Path(folder) / (DAY.isoformat() + ".json")
            base = snapshot()
            for change in (
                {"date": "2027-12-30"}, {"calendar": "usa"},
                {"schema_version": "9"}, {"stale": "false"},
                {"retrieved_at": (NOW + timedelta(seconds=1)).isoformat()},
                {"retrieved_at": "2027-12-31T18:00:00"},
                {"warnings": None}, {"sources": []},
                {"readings": {"first": "garbage"}},
                {"mass_prayers": {"collect": "PRIVATE FIXTURE"}},
                {"reading_options": {"guadalajara_proper": {"first": "PRIVATE FIXTURE"}}},
                {"official_metadata": {"verified_date": "2027-12-30"}},
            ):
                with self.subTest(change=change):
                    path.write_text(json.dumps({**base, **change}))
                    original = path.read_bytes()
                    with self.assertRaises(RuntimeError):
                        liturgy.get(DAY, directory=folder, now=NOW,
                                    fetcher=lambda _: (_ for _ in ()).throw(OSError("offline")))
                    self.assertEqual(path.read_bytes(), original)
            path.write_bytes(b" " * (cache_contract.MAX_CACHE + 1))
            with self.assertRaises(ValueError):
                cache_contract.load(path, DAY, NOW, liturgy.TTL)
            path.write_text("{broken")
            with self.assertRaises(ValueError):
                cache_contract.load(path, DAY, NOW, liturgy.TTL)
            good = liturgy.get(DAY, directory=folder, now=NOW, fetcher=lambda _: raw())
            self.assertEqual(good["coverage"]["completeness"], "partial")

    def test_shared_archive_freshness_and_mcp_read_only(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / (DAY.isoformat() + ".json")
            base = snapshot()
            path.write_text(json.dumps(base))
            original = path.read_bytes()
            later = NOW + timedelta(days=3)
            with patch.object(provider.liturgy, "cache_dir", return_value=Path(folder)), \
                 patch.object(provider, "datetime") as clock:
                clock.now.return_value = later
                plan = provider.cached_plan(DAY.isoformat())
                self.assertFalse(plan["stale"])
                self.assertEqual(plan["sources"][0]["url"], base["sources"][0]["url"])
            self.assertEqual(liturgy.get(DAY, directory=folder, now=later,
                                        fetcher=lambda _: self.fail("historical refetch")), base)
            self.assertEqual(path.read_bytes(), original)
            path.write_text(json.dumps({**base, "stale": True}))
            with patch.object(provider.liturgy, "cache_dir", return_value=Path(folder)), \
                 patch.object(provider, "datetime") as clock:
                clock.now.return_value = later
                self.assertTrue(provider.cached_plan(DAY.isoformat())["stale"])

    def test_year_boundary_and_calendar_only_cache(self):
        with TemporaryDirectory() as folder:
            ordinary = liturgy.get(DAY, directory=folder, now=NOW, fetcher=lambda _: raw())
            self.assertEqual(ordinary["coverage"]["completeness"], "partial")
            day = date(2028, 1, 1)
            with patch.object(extended, "get", wraps=extended.get) as route, \
                 patch.object(extended, "calculate", side_effect=AssertionError("use injected engine")):
                # Check the public dispatch independently of the local Node runtime.
                expected = extended.get(day, directory=folder, now=NOW, engine=calendar)
                self.assertEqual(liturgy.get(day, directory=folder, now=NOW), expected)
                self.assertEqual(route.call_args.args[0], day)
            self.assertEqual(expected["coverage"]["completeness"], "calendar_only")
            self.assertTrue(all(v is None for v in expected["readings"].values()))
            path = Path(folder) / (day.isoformat() + ".json")
            bad = copy.deepcopy(expected)
            bad["readings"]["first"] = {"citation": "Rev 1:1", "text": None}
            path.write_text(json.dumps(bad))
            with self.assertRaises(RuntimeError):
                extended.get(day, directory=folder, now=NOW,
                             engine=lambda _: (_ for _ in ()).throw(RuntimeError("offline")))
            with self.assertRaises(RuntimeError):
                extended.get(day, directory=folder, now=NOW,
                             engine=lambda _: {"date": "2028-01-02", "calendar": "mexico"})
        for day in (date(2025, 12, 31), date(2101, 1, 1)):
            with self.assertRaises(ValueError):
                liturgy.get(day)

class ReadingContractTests(unittest.TestCase):
    def test_missing_second_required_only_on_sundays_and_solemnities(self):
        for day, rank, required in ((DAY, "weekday", False),
                                    (date(2027, 12, 26), "feast", True),
                                    (date(2027, 12, 25), "SOLEMNITY", True)):
            with self.subTest(day=day, rank=rank):
                data = snapshot(day, rank=rank)
                plan = reading_plan(day, data)
                self.assertEqual(plan["second_reading_required"], required)
                second = [r for r in plan["readings"] if r["role"] == "second"]
                self.assertEqual(len(second), int(required))
                self.assertEqual(plan["status"], "partial" if required else "available")
                if required:
                    self.assertEqual(second[0]["status"], "reference_unavailable")
                with patch.object(daily_text.liturgy, "get", return_value=data), \
                     patch.object(daily_text, "lookup", return_value=[]):
                    self.assertEqual(daily_text.display(day, out=io.StringIO()), 2 if required else 0)

    def test_malformed_optional_distinct_from_absent_and_no_protected_text(self):
        data = raw()
        data["readings"].append({"id": "second-reading", "citation": None, "text": "PRIVATE FIXTURE"})
        snap = liturgy.normalize(data, DAY, "https://example.org", NOW)
        plan = reading_plan(DAY, snap)
        self.assertEqual(plan["status"], "partial")
        second = next(r for r in plan["readings"] if r["role"] == "second")
        self.assertEqual(second["status"], "reference_malformed")
        self.assertNotIn("PRIVATE FIXTURE", json.dumps(snap))
        data["readings"][-1]["citation"] = "1 Cor 1:1"
        self.assertEqual(reading_plan(DAY, liturgy.normalize(data, DAY, "https://example.org", NOW))["status"], "available")

    def test_links_reject_impossible_single_chapter_and_preserve_fragments(self):
        for bad in ("3 John 2:1", "Jude 1:2-2:1", "Phlm 1:2; 2:1"):
            self.assertEqual(dhh_passages(bad), ([], None))
        ranges, note = dhh_passages("3 John 1:5d-8e")
        self.assertEqual([(r["chapter"], r["first"], r["last"]) for r in ranges], [(1, 5, 8)])
        self.assertIn("versículo completo", note)
