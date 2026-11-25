# Liturgia provider contract v1

Related to arthexis/gway-remote#730.

The Python building blocks are transport-independent. `reading_plan` projects
trusted calendar metadata (no fetch or cache writes) into explicit form,
provenance, coverage, status and validated reference segments. It does not
include Scripture text. `BibleReadApi` connects to the installed clible engine
using SQLite mode=ro and query_only, no migrations or history recording.
All requests use an explicit translation ID; dhh aliases spanishdhh.

Initial response shapes:
- readings: schema_version, date, calendar, translation_id, requested_form,
  selected_form, coverage, stale, status, sources, readings[].role/label/citation/segments/status/note.
- translations: default_translation_id, items[].id/name/language/books/text_available.
- books: translation_id, items[].id/name/testament/chapters (actual installed chapters).
- verse: translation_id, text_available, items[].book_id/chapter/verse/text,
  total, next_offset. Exact structured book ID and chapter, optional range.
- search: same paginated response; phrase, words (AND/OR/NOT), bounded wildcard;
  optional testament or book. No search history is persisted.

Text is denied by default. Deployment must independently establish edition
provenance before enabling public-domain WEB/SBLM text; DHH remains references
only unless a later separately reviewed rights policy authorizes remote text.
No public endpoint, cache of protected text, or logging of results. Do not
silently substitute editions.

Remaining: trusted revision-pinned provider runner with installed clible
dependency, authenticated read-only routing, cache-only/dated metadata
availability contract, joining reading segments to verse results with exact
versification validation, analytics and comparisons, real disposable SQLite
tests, request-size/output/time budgets at the transport layer, Android
integration and physical acceptance. No production registration in this PR.

The `melquisedec-liturgia-mcp` entry point now exposes six bounded stdio
JSON-RPC tools with explicit read-only annotations. Readings are cache-only:
missing dates report `cache_unavailable`, expired data reports `stale`.
Analytics reports installed book/chapter counts, never word frequencies.
The transport uses a fixed per-user SQLite database and denies all remote
verse text until an independently reviewed deployment policy is implemented.
Provider installation and authenticated gateway registration remain separate.

Reviewed SBLM opt-in: eBible.org identifies edition spablm (2026-10-30)
as public domain and a draft in revision. The exact imported USFX digest
and canonical ordered verse-row digest are pinned in edition_rights.py.
Both disposable and installed imports matched 38,058 verses / 81 books.
A changed or unrecognized edition remains references-only. DHH remains
default and references-only; SBLM must be explicitly selected.
