import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from melquisedec.bible_read import BibleReadApi, read_connection


class BibleReadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "fixture.sqlite"
        with sqlite3.connect(self.path) as conn:
            conn.executescript("""
                CREATE TABLE translations(id TEXT PRIMARY KEY, name TEXT, language TEXT);
                CREATE TABLE books(id TEXT PRIMARY KEY, name TEXT, testament TEXT, position INTEGER);
                CREATE TABLE verses(translation_id TEXT, book_id TEXT, chapter INTEGER, verse INTEGER, text TEXT);
                INSERT INTO translations VALUES ('spanishdhh','Fixture DHH','es'), ('spablm','Fixture SBLM','es');
                INSERT INTO books VALUES ('JHN','John','NT',1), ('TOB','Tobit','DEU',2);
                INSERT INTO verses VALUES ('spanishdhh','JHN',1,1,'synthetic restricted'),
                    ('spablm','JHN',1,1,'synthetic public'), ('spablm','TOB',1,1,'synthetic public');
                CREATE VIRTUAL TABLE verses_fts USING fts5(text, content='verses', content_rowid='rowid');
                INSERT INTO verses_fts(verses_fts) VALUES ('rebuild');
            """)

    def api(self, conn, verified=()):
        api = BibleReadApi(conn, verified_text_editions=verified)
        repo = Mock()
        repo.get_verses.return_value = [
            {"book_id": "JHN", "chapter": 1, "verse": n, "text": "synthetic"} for n in (1, 2)
        ]
        repo.search_text.return_value = repo.get_verses.return_value
        api._repo = lambda: repo
        return api, repo

    def test_catalog_availability_and_read_only(self):
        with read_connection(self.path) as conn:
            api, _ = self.api(conn, ["spablm"])
            self.assertEqual(api.translations()["default_translation_id"], "spanishdhh")
            self.assertEqual([x["id"] for x in api.books("dhh")["items"]], ["JHN"])
            self.assertEqual([x["id"] for x in api.books("spablm")["items"]], ["JHN", "TOB"])
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM verses")
            with self.assertRaisesRegex(ValueError, "translation_unavailable"):
                api.books("missing")

    def test_explicit_text_gate_and_pagination(self):
        with read_connection(self.path) as conn:
            api, repo = self.api(conn, ["spanishdhh", "spablm"])
            result = api.verse("JHN", 1, translation="dhh", limit=1)
            self.assertEqual(result["translation_id"], "spanishdhh")
            self.assertEqual(result["next_offset"], 1)
            self.assertIsNone(result["items"][0]["text"])
            repo.get_verses.assert_called_with("spanishdhh", "JHN", 1)
            self.assertEqual(api.verse("JHN", 1, translation="spablm")["items"][0]["text"], "synthetic")
            default_deny, _ = self.api(conn)
            self.assertIsNone(default_deny.verse("JHN", 1, translation="spablm")["items"][0]["text"])
            with self.assertRaisesRegex(ValueError, "invalid_limit"):
                api.verse("JHN", 1, limit=101)

    def test_search_quoted_and_scoped(self):
        with read_connection(self.path) as conn:
            api, repo = self.api(conn)
            result = api.search('word" OR other', translation="dhh", testament="DEU")
            self.assertEqual(result["total"], 0)
            result = api.search("synthetic", translation="dhh", limit=1)
            self.assertEqual(result["total"], 1)
            self.assertIsNone(result["items"][0]["text"])
            self.assertEqual(api.search("synthetic", translation="spablm", testament="DEU")["total"], 1)
            with self.assertRaisesRegex(ValueError, "invalid_scope"):
                api.search("word", testament="NT", book_id="JHN")
            with self.assertRaisesRegex(ValueError, "invalid_wildcard"):
                api.search("a**", mode="wildcard")
