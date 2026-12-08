"""Structured, transport-independent Liturgia reading plans.

This layer accepts factual calendar metadata; it never fetches or publishes
protected text, refreshes a cache, or executes a shell command.
"""
from datetime import date
import re

from .daily_text import BOOK_IDS, ROLES, parse_citation, select, reference_info, second_required
from .dhh_links import dhh_passages

SCHEMA_VERSION = 1
DEFAULT_TRANSLATION = "spanishdhh"


def translation_id(value=DEFAULT_TRANSLATION):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{2,40}", value):
        raise ValueError("invalid_translation")
    return DEFAULT_TRANSLATION if value.casefold() == "dhh" else value


def reading_plan(day, data, *, form="auto", translation=DEFAULT_TRANSLATION):
    """Return a JSON-ready plan, including unavailable and partial readings.

    Metadata is supplied by the trusted liturgy layer, not by remote clients.
    Text retrieval is a separate operation governed by edition permissions.
    """
    if not isinstance(day, date) or not isinstance(data, dict):
        raise ValueError("invalid_date")
    if data.get("date") != day.isoformat() or data.get("calendar") != "mexico":
        raise ValueError("calendar_mismatch")
    if form not in ("auto", "ordinary", "proper"):
        raise ValueError("invalid_form")
    tid = translation_id(translation)
    coverage = data.get("coverage") or {}
    result = {
        "schema_version": SCHEMA_VERSION,
        "date": day.isoformat(),
        "timezone": "America/Monterrey",
        "calendar": "mexico",
        "translation_id": tid,
        "requested_form": form,
        "selected_form": None,
        "selection_source": None,
        "celebration": (data.get("celebration", {}).get("title") or {}).get("es"),
        "color": data.get("color"),
        "coverage": coverage.get("completeness", "partial"),
        "stale": bool(data.get("stale")),
        "retrieved_at": data.get("retrieved_at"),
        "sources": [
            {k: entry[k] for k in ("name", "url", "license", "scope") if k in entry}
            for entry in data.get("sources", []) if isinstance(entry, dict)
        ],
        "readings": [],
        "status": "available",
    }
    if result["coverage"] == "calendar_only":
        return {**result, "status": "calendar_only"}
    try:
        _, citations, source = select(day, form, data={**data, "stale": False})
    except ValueError:
        return {**result, "status": "form_unavailable"}
    proper = source.startswith("Propias")
    result["selected_form"] = "proper" if proper else "ordinary"
    result["second_reading_required"] = second_required(day, data)
    result["selection_source"] = source
    for key, label in ROLES:
        citation, state = reference_info(data, citations, key, proper=proper)
        if citation is None:
            required = key in ("first", "psalm", "gospel") or (key == "second" and second_required(day, data))
            if required or state == "reference_malformed":
                result["status"] = "partial"
                result["readings"].append({
                    "role": key, "label": label, "citation": None,
                    "segments": [], "ranges": [], "status": state, "note": None,
                })
            continue
        segments, note = parse_citation(
            citation, tid,
            psalm_numbering="unverified" if key == "psalm" and proper else "hebrew",
        )
        if not segments:
            result["status"] = "partial"
        ranges = []
        for segment in segments:
            book, chapter, first, last = re.fullmatch(r"(.+?)\s+(\d+):(\d+)(?:-(\d+))?", segment).groups()
            ranges.append({"book_id": BOOK_IDS[book], "chapter": int(chapter),
                           "first": int(first), "last": int(last or first)})
        external, external_note = dhh_passages(
            citation, psalm_numbering="unverified" if key == "psalm" and proper else "hebrew",
        ) if tid == DEFAULT_TRANSLATION else ([], None)
        result["readings"].append({
            "role": key, "label": label, "citation": citation,
            "dhh_passages": external, "dhh_note": external_note,
            "segments": segments, "ranges": ranges, "status": "reference_available" if segments else "unverified",
            "note": note,
        })
    if result["stale"]:
        result["status"] = "stale"
    return result
