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

The `melquisedec-liturgia-mcp` entry point now exposes eight bounded stdio
JSON-RPC tools with explicit read-only annotations. Readings prefer the owner cache. A missing or invalid date snapshot within
2026–2027 may be read from the fixed public Ambo Mexico ordinary dataset
using one bounded HTTPS request (no redirects, no cache writes, no official
proper readings inferred). If the source fails, return `cache_unavailable`.
Archived valid snapshots do not expire solely because of age; explicitly
stale snapshots retain citations and stale status. A missing Bible database
never discards valid citations or authorizes protected text.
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

### Reviewed pin migration and rollback

On gway-001, use the existing owner-only installer from a clean reviewed
checkout on main. A replacement requires the exact previously installed
revision: `scripts/install-provider.sh NEW_SHA --expected-current OLD_SHA`.
The old release remains immutable and runnable. The installer checks the
canonical previous manifest, verifies the eight read-only tools (also accepting the legacy six on the previous pin),
serializes cooperating invocations using the owner lock and atomically
renames a same-directory staged manifest. If local post-swap verification
fails it restores the pre-staged previous manifest only if the current bytes
still match the new pin. Repeating the same installed revision is a no-op
after a local tool check. Verify the live authenticated federated catalog and
readings separately; local success alone is not federation convergence.
On failed live acceptance, roll back using the same reviewed installer:
`scripts/install-provider.sh OLD_SHA --expected-current NEW_SHA` (the current installer recognizes reviewed ancestors through P1).
No DB, cache, timer, credentials, permissions or other provider changes.
Do not bypass the expected-current check or overwrite a changed third pin.

### Cache and reading completeness contract

CLI and MCP share the same bounded, metadata-only snapshot validator. Invalid or future timestamps, wrong date/calendar/schema, malformed reading shape and readings in a calendar-only snapshot invalidate the cache. Explicitly stale snapshots remain stale; historical snapshots do not expire by age, while today/future use the same 24-hour TTL. CLI refresh can write only a verified replacement; MCP never writes the owner cache. On cache miss MCP uses the fixed bounded ordinary source for 2026–2027 only; this fallback carries explicit partial coverage/provenance and cannot manufacture proper readings. A present malformed citation is `reference_malformed`, an absent required reference is `reference_unavailable`, and a syntactically present but unresolvable citation remains `unverified`. Missing second readings on Sundays/solemnities are partial (`second_reading_required`); absent optional readings on weekdays are not automatically errors. `calendar_only` remains reference-free. DHH ranges are reference-only, including whole-verse links for lettered fragments; single-chapter books must stay in chapter 1. No rights policy change.

### Divine Office v1

Federated names are liturgia__hours and liturgia__hours_coverage. The mobile
liturgia-read command takes {"tool":"hours","arguments":{"day":"2026-12-24","hour":"vespers"}}.
Omitting day selects today in America/Monterrey. Omitting hour selects all eight.
Coverage accepts only the optional boolean demo. Both tools default to disabled
and bypass SQLite, network, and caches. Explicit demo=true selects only the
synthetic examples in [hours.md](hours.md). No fallback to demo.
Responses follow that document with integer schema_version 1 for mobile.
Disabled and unavailable are successful queries with empty results. Malformed
inputs are MCP errors. Clients must check status and source before rendering.
