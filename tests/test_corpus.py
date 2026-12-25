import io
import unittest
from importlib.util import find_spec

from melquisedec import corpus as c


class CorpusTests(unittest.TestCase):
    def test_cues(self):
        self.assertEqual(c.cues("Don't be afraid."), (False, False, True))
        self.assertEqual(c.cues("He was afraid. Fear not!"), (False, True, True))
        self.assertFalse(c.cues("kept from recognizing him")[0])
        self.assertTrue(c.cues("Their eyes were opened")[0])
        self.assertIn("LUK 24:31", c.SCENES)

    def test_usfm(self):
        verse = r'\wj Don’\+w t|strong="G1"\+w* be afraid.\wj*\f + \ft terror\f*'
        self.assertEqual(c.cues(c.clean_usfm(verse)), (False, False, True))

    def test_calendar_gap(self):
        with self.assertRaisesRegex(ValueError, "date"):
            c.annotate(io.StringIO("date\n"), {})

    def test_address(self):
        self.assertEqual(c.web_address("ROM", 16, 27), (14, 26))
        self.assertEqual(c.web_address("PSA", 51, 3), (51, 1))
        data = {"LUK": {1: {1: "a", 2: "b", 3: "c"}, 2: {1: "d"}}}
        found = c.passage(data, "LUK 1:1a-1:1b;LUK 1:3-2:1")
        self.assertEqual(list(found.values()), ["a", "c", "d"])
        with self.assertRaises(KeyError):
            c.passage(data, "LUK 1:1-1:4")

    def test_repeated_citations_are_one_unit(self):
        row = dict(slot="gospel", citation="x", fear="v1;v2", reassurance="v2;v3",
                   first_cue="fear")
        test = c.within_gospel([row, row])
        self.assertEqual(test["unique_with_both"], 1)
        self.assertAlmostEqual(test["p_upper_fear_first"], 1/3)

    @unittest.skipUnless(find_spec("numpy"), "optional research dependency")
    def test_permutations(self):
        days = {}
        for i in range(1, 6):
            day = f"2024-04-0{i}"
            days[day] = [dict(date=day, season="season.easter", slot="gospel",
                              primary=1, mapped=1, sunday="B", weekday="II", patch="",
                              citation=str(i), recognition="", scene=i<=2,
                              fear=i==1, reassurance=i==2)]
        result = c.summarize(days, 65, 42)
        self.assertEqual(result, c.summarize(days, 65, 42))
        stats = result["comparisons"]["slot"]
        self.assertEqual(stats["gospel_fear_then_reassurance"]["observed"], 1)
        self.assertEqual(stats["gospel_reassurance_then_fear"]["observed"], 0)
        self.assertEqual(stats["easter_gospel_scene"]["mean"], 2)
        self.assertEqual(stats["day_fear_and_reassurance"]["mean"], 0)

    def test_snapshot(self):
        from pathlib import Path
        import csv
        import gzip
        import hashlib

        path = Path(__file__).resolve().parents[1] / "tools/research/mx-2024-2029.tsv.gz"
        data = gzip.decompress(path.read_bytes())
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "3ba0bf20d51e86a4ea12e4f9087f1f2d74d71e1075fd072d5c8e50d5c950e5f2")
        rows = list(csv.DictReader(io.StringIO(data.decode()), delimiter="\t"))
        main = [r for r in rows if r["form"] == "1" and r["service"] in c.SERVICES]
        self.assertEqual(len(main), 9050)
        self.assertEqual(sum(bool(r["patch"]) for r in main), 15)
        gospels = [r for r in main if r["slot"] == "gospel"]
        self.assertEqual([r["date"] for r in gospels],
                         [(c.START + c.timedelta(days=i)).isoformat() for i in range(2191)])
        self.assertEqual(len({r["citation"] for r in gospels}), 445)
        self.assertEqual(len({(r["sunday"], r["weekday"]) for r in gospels}), 6)
        emmaus = next(r for r in gospels if r["date"] == "2026-04-08")
        self.assertEqual(emmaus["citation"], "LUK 24:13-24:35")
