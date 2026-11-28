import unittest
from datetime import date

from melquisedec.dhh_links import dhh_passages
from melquisedec.read_api import reading_plan


class DhhLinkTests(unittest.TestCase):
    def test_discontinuous_and_cross_chapter(self):
        ranges, note = dhh_passages("Rev 20:1-4, 11-21:2")
        self.assertEqual(ranges, [
            {"book_id": "REV", "chapter": 20, "first": 1, "end_chapter": 20, "last": 4},
            {"book_id": "REV", "chapter": 20, "first": 11, "end_chapter": 21, "last": 2},
        ])
        self.assertIsNone(note)
        self.assertEqual([r["chapter"] for r in dhh_passages("Rev 1:1-4; 2:1-5")[0]], [1, 2])
        self.assertEqual(dhh_passages("Phil 3:17—4:1")[0][0]["end_chapter"], 4)

    def test_psalm_mapping_and_parts(self):
        r, note = dhh_passages("Ps 84:3, 4, 5-6a, 8a")
        self.assertEqual([(x["first"], x["last"]) for x in r], [(2, 2), (3, 3), (4, 5), (7, 7)])
        self.assertIn("ajustada", note)
        self.assertIn("versículo completo", note)
        r, note = dhh_passages("Ps 95:1-2, 3-5, 6-7ab")
        self.assertEqual([(x["first"], x["last"]) for x in r], [(1, 2), (3, 5), (6, 7)])
        self.assertIn("versículo completo", note)
        self.assertFalse(dhh_passages("Ps 84:3", psalm_numbering="unverified")[0])
        self.assertEqual(dhh_passages("Ps 85:3")[0][0]["first"], 2)
        self.assertEqual(dhh_passages("Ps 51:3-5")[0][0]["first"], 1)
        self.assertEqual(dhh_passages("Ps 23:1b-3a")[0][0]["first"], 1)
        self.assertFalse(dhh_passages("Ps 51:1")[0])
        self.assertFalse(dhh_passages("Ps 95:12")[0])
        from melquisedec.dhh_psalms import PSALM_OFFSETS, PSALM_LAST
        self.assertEqual(len(PSALM_LAST), 150)
        for chapter, last in enumerate(PSALM_LAST, 1):
            source_last = last - PSALM_OFFSETS[chapter]
            self.assertEqual(dhh_passages(f"Ps {chapter}:{source_last}")[0][0]["last"], last)
            self.assertFalse(dhh_passages(f"Ps {chapter}:{source_last+1}")[0])

    def test_deuterocanonical_and_invalid_refs(self):
        for citation, bid in [("Tobías 1,1", "TOB"), ("Judit 2:1", "JDT"),
                              ("Sabiduría 6:12-16", "WIS"), ("Sirácide 3:1", "SIR"),
                              ("Baruc 4:1", "BAR"), ("1 Macabeos 2:1", "1MA"),
                              ("2 Macabeos 7:1", "2MA")]:
            self.assertEqual(dhh_passages(citation)[0][0]["book_id"], bid)
        for bad in ("Luke 1", "Rev 20:1-4, garbage", "Rev 20:11-19:2",
                    "Rev 20:0", "Rev 20:1-999", "Daniel griego 13:1", "https://evil 1:1"):
            self.assertFalse(dhh_passages(bad)[0])
        self.assertEqual(dhh_passages("3 John 5-8")[0][0]["chapter"], 1)

    def test_plan_external_does_not_depend_on_local_or_rights(self):
        day = date(2026, 11, 27)
        data = {"date": day.isoformat(), "calendar": "mexico", "readings": {
            "first": {"citation": "Rev 20:1-4, 11-21:2", "text": "PRIVATE FIXTURE"},
            "psalm": {"citation": "Ps 84:3, 4, 5-6a, 8a"},
            "gospel": {"citation": "Luke 21:29-33"},
        }}
        plan = reading_plan(day, data)
        self.assertEqual(len(plan["readings"][0]["dhh_passages"]), 2)
        self.assertEqual(len(plan["readings"][1]["dhh_passages"]), 4)
        self.assertNotIn("PRIVATE FIXTURE", str(plan))
        other = reading_plan(day, data, translation="spablm")
        self.assertFalse(other["readings"][0]["dhh_passages"])
