"""Reference-only DHH online links. No text retrieval and no external requests.

Bible Gateway lists DHH third edition, including deuterocanonicals:
https://www.biblegateway.com/versions/Dios-Habla-Hoy-DHH-Biblia/
Keep external versification distinct from the local clible edition.
"""
import re
from .daily_text import BOOKS, BOOK_IDS, unaccent

# Books with explicit independent DHH catalog entries. Greek additions whose
# source numbering is not verified must not be guessed.
ONLINE_BOOKS = frozenset(list(BOOK_IDS.values())[:66]) | frozenset(
    ("TOB", "JDT", "WIS", "SIR", "BAR", "1MA", "2MA", "ESG", "LJE", "SUS", "BEL"))
# Hebrew/Ambo -> displayed DHH English-scheme numbering; chapter-specific
# numeric metadata derived from Copenhagen Alliance standard eng.json, pinned
# revision 519af776ab65d89a51e37f750779250f940459ef (CC BY-SA 4.0).
# See docs/dhh-versification.md for provenance, limits, and attribution.
from .dhh_psalms import PSALM_OFFSETS, PSALM_LAST
SINGLE_CHAPTER = frozenset(("OBA", "PHM", "2JN", "3JN", "JUD", "LJE", "SUS", "BEL"))
VERSE = r"\d{1,3}[a-e]{0,3}"
PART = re.compile(rf"(?:(\d{{1,3}}):)?({VERSE})(?:-((?:\d{{1,3}}:)?)({VERSE}))?")


def dhh_passages(citation, *, psalm_numbering="hebrew"):
    """Return external typed ranges, including genuine cross-chapter spans.

    A lettered verse is deliberately linked to its containing whole verse,
    with an explicit note. Never silently expand an underspecified chapter.
    """
    if not isinstance(citation, str) or len(citation) > 500:
        return [], None
    value = citation.strip().replace("–", "-").replace("—", "-")
    value = re.sub(r"\s*-\s*", "-", value)
    value = re.sub(r"\s*:\s*", ":", value)
    match = re.fullmatch(r"(.+?)\s+(\d{1,3})\s*[:,]\s*(.+)", value)
    if match:
        raw_book, chapter, spec = match.groups()
    else:
        match = re.fullmatch(r"(.+?)\s+(\d.+|\d)", value)
        if not match:
            return [], None
        raw_book, spec = match.groups()
        chapter = "1"
        canonical = BOOKS.get(unaccent(raw_book))
        if BOOK_IDS.get(canonical) not in SINGLE_CHAPTER:
            return [], None
    canonical = BOOKS.get(unaccent(raw_book))
    code = BOOK_IDS.get(canonical)
    if code not in ONLINE_BOOKS:
        return [], None
    # Greek Esther and Daniel additions need explicit, independently checked
    # versification. Never map them to the canonical Hebrew book.
    if code in ("ESG", "SUS", "BEL", "LJE"):
        return [], None
    current = int(chapter)
    ranges = []
    partial = False
    notes = []
    spec = re.sub(r"\s+(?:and|y)\s+", ",", spec, flags=re.I)
    parts = re.split(r"\s*[,.;]\s*", spec.strip())
    if not 1 <= len(parts) <= 30:
        return [], None
    for part in parts:
        m = PART.fullmatch(part)
        if not m:
            return [], None
        start_ch, first, end_ch, last = m.groups()
        ch = int(start_ch) if start_ch else current
        end = int(end_ch.rstrip(":")) if end_ch else ch
        a = int(re.match(r"\d+", first)[0])
        b = int(re.match(r"\d+", last or first)[0])
        partial |= any(c.isalpha() for c in first + (last or ""))
        if not (1 <= ch <= end <= 150 and end - ch <= 3 and
                1 <= a <= 200 and 1 <= b <= 200 and (end != ch or a <= b)):
            return [], None
        if code in SINGLE_CHAPTER and (ch != 1 or end != 1):
            return [], None
        current = end
        if code == "PSA":
            if psalm_numbering != "hebrew" or ch != end or ch not in PSALM_OFFSETS:
                return [], None
            shift = PSALM_OFFSETS[ch]
            a, b = a + shift, b + shift
            if not 1 <= a <= b <= PSALM_LAST[ch - 1]:
                return [], None
            if shift:
                notes.append(f"Salmo {ch}: numeración DHH ajustada ({shift:+d}).")
        if code == "ZEC" and unaccent(raw_book) in ("zac", "zacarias") and ch == end == 2:
            if (a, b) != (14, 17):
                return [], None
            a, b = 10, 13
            notes.append("Zacarías 2,14-17 = DHH 2,10-13.")
        ranges.append({"book_id": code, "chapter": ch, "first": a,
                       "end_chapter": end, "last": b})
    if partial:
        notes.append("Los fragmentos a/b/c/d/e se enlazan al versículo completo.")
    return ranges, " ".join(dict.fromkeys(notes)) or None
