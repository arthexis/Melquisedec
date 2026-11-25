"""Read-only adapter to the installed clible engine.

This is a provider building block, not an HTTP/MCP endpoint. The caller supplies
a trusted database path and runs in an environment with the pinned clible
package installed. No migration, CLI search history, or shell invocation.
"""
from contextlib import contextmanager
from pathlib import Path
import re
import sqlite3
import time

from .read_api import SCHEMA_VERSION, DEFAULT_TRANSLATION, translation_id

# Explicitly reviewed public-domain editions only. Protected editions return
# reference metadata, not verse text or derived word-frequency lists.
PUBLIC_DOMAIN_CANDIDATES = frozenset(("spablm", "web"))


@contextmanager
def read_connection(path):
    conn = sqlite3.connect(Path(path).resolve(strict=True).as_uri() + "?mode=ro",
                           uri=True, timeout=2)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        deadline = time.monotonic() + 5
        conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
        conn.create_function("REGEXP", 2,
                             lambda pattern, value: bool(value and re.search(pattern, value, re.I)))
        yield conn
    finally:
        conn.close()


def page(rows, offset, limit, *, include_text):
    if type(offset) is not int or not 0 <= offset <= 40000:
        raise ValueError("invalid_offset")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("invalid_limit")
    items = []
    for row in rows[offset:offset + limit]:
        item = {k: row[k] for k in ("book_id", "chapter", "verse")}
        item["text"] = row["text"] if include_text else None
        items.append(item)
    return {"items": items, "total": len(rows),
            "next_offset": offset + limit if offset + limit < len(rows) else None}


class BibleReadApi:
    def __init__(self, conn, *, verified_text_editions=()):
        self.conn = conn
        # Deployment verifies provenance and opts in; IDs alone are not proof.
        self.text_editions = frozenset(verified_text_editions) & PUBLIC_DOMAIN_CANDIDATES

    def _translation(self, value):
        tid = translation_id(value)
        if self.conn.execute("SELECT 1 FROM translations WHERE id=?", (tid,)).fetchone() is None:
            raise ValueError("translation_unavailable")
        return tid

    def translations(self):
        rows = self.conn.execute("""
            SELECT t.id, t.name, t.language, COUNT(DISTINCT v.book_id) AS books
            FROM translations t LEFT JOIN verses v ON v.translation_id=t.id
            GROUP BY t.id ORDER BY t.id
        """)
        return {"schema_version": SCHEMA_VERSION, "default_translation_id": DEFAULT_TRANSLATION,
                "items": [{**dict(row), "text_available": row["id"] in self.text_editions} for row in rows]}

    def books(self, translation=DEFAULT_TRANSLATION):
        tid = self._translation(translation)
        rows = self.conn.execute("""
            SELECT b.id, b.name, b.testament, b.position, v.chapter
            FROM books b JOIN verses v ON v.book_id=b.id AND v.translation_id=?
            GROUP BY b.id,v.chapter ORDER BY b.position,v.chapter
        """, (tid,))
        items = {}
        for row in rows:
            book = items.setdefault(row["id"], {k: row[k] for k in ("id", "name", "testament")})
            book.setdefault("chapters", []).append(row["chapter"])
        return {"schema_version": SCHEMA_VERSION, "translation_id": tid, "items": list(items.values())}

    def _book(self, book_id):
        if not isinstance(book_id, str) or not re.fullmatch(r"[A-Z0-9]{3}", book_id):
            raise ValueError("invalid_book")
        if self.conn.execute("SELECT 1 FROM books WHERE id=?", (book_id,)).fetchone() is None:
            raise ValueError("book_unavailable")
        return book_id

    def _repo(self):
        from clible.db.repositories.verse_repo import VerseRepo
        return VerseRepo(self.conn)

    def verse(self, book_id, chapter, *, first=None, last=None,
              translation=DEFAULT_TRANSLATION, offset=0, limit=100):
        tid, bid = self._translation(translation), self._book(book_id)
        if type(chapter) is not int or not 1 <= chapter <= 200:
            raise ValueError("invalid_chapter")
        if first is None and last is None:
            rows = self._repo().get_verses(tid, bid, chapter)
        else:
            last = first if last is None else last
            if type(first) is not int or type(last) is not int or not 1 <= first <= last <= 200:
                raise ValueError("invalid_range")
            rows = self._repo().get_verses_in_range(tid, bid, chapter, first, last)
        return {"schema_version": SCHEMA_VERSION, "translation_id": tid,
                "text_available": tid in self.text_editions,
                **page(rows, offset, limit, include_text=tid in self.text_editions)}

    def search(self, query, *, mode="phrase", operator="AND", testament=None,
               book_id=None, translation=DEFAULT_TRANSLATION, offset=0, limit=25):
        tid = self._translation(translation)
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 160 or len(query) > 160:
            raise ValueError("invalid_query")
        if testament is not None and (testament not in ("OT", "NT", "DEU") or book_id is not None):
            raise ValueError("invalid_scope")
        scope = {}
        if testament:
            scope["book_ids"] = tuple(row[0] for row in self.conn.execute(
                "SELECT id FROM books WHERE testament=?", (testament,)))
        elif book_id:
            scope["book_id"] = self._book(book_id)
        if mode == "wildcard":
            # One wildcard maximum: keep the existing escaped clible syntax
            # but bound regex work for remotely supplied input.
            if len(query) > 48 or query.count("*") + query.count("?") > 1 or not any(c.isalnum() for c in query):
                raise ValueError("invalid_wildcard")
            from clible.services.search_query import SearchQuery
            match = SearchQuery([query], mode="wildcard").to_regex_pattern()
            source, condition = "verses v", "v.text REGEXP ?"
        elif mode in ("phrase", "words"):
            if operator not in ("AND", "OR", "NOT"):
                raise ValueError("invalid_operator")
            terms = [query.strip()] if mode == "phrase" else query.split()
            if len(terms) > 12 or not all(any(c.isalnum() for c in term) for term in terms):
                raise ValueError("invalid_query")
            # Quote each term so user input cannot inject FTS expressions.
            quoted = ['"' + term.replace('"', '""') + '"' for term in terms]
            match = (" " + operator + " ").join(quoted)
            # Force FTS first: SQLite 3.40 otherwise scans each translation row.
            source, condition = "verses_fts f CROSS JOIN verses v ON v.rowid=f.rowid", "f.text MATCH ?"
        else:
            raise ValueError("invalid_mode")
        return self._search_page(source, condition, match, tid, scope, offset, limit)

    def _search_page(self, source, condition, match, tid, scope, offset, limit):
        # Validate pagination before running any expensive query.
        page([], offset, limit, include_text=False)
        args = [match, tid]
        where = condition + " AND v.translation_id=?"
        if "book_ids" in scope:
            ids = scope["book_ids"]
            if not ids:
                where += " AND 0"
            else:
                where += " AND v.book_id IN (" + ",".join("?" for _ in ids) + ")"
                args.extend(ids)
        elif "book_id" in scope:
            where += " AND v.book_id=?"
            args.append(scope["book_id"])
        base = " FROM " + source + " WHERE " + where
        total = self.conn.execute("SELECT count(*)" + base, args).fetchone()[0]
        allowed = tid in self.text_editions
        text = "v.text" if allowed else "NULL AS text"
        rows = self.conn.execute(
            "SELECT v.book_id,v.chapter,v.verse," + text + base +
            " ORDER BY v.book_id,v.chapter,v.verse LIMIT ? OFFSET ?", [*args, limit, offset]
        )
        return {"schema_version": SCHEMA_VERSION, "translation_id": tid, "text_available": allowed,
                "items": [dict(row) for row in rows], "total": total,
                "next_offset": offset + limit if offset + limit < total else None}
