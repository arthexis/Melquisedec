"""Bounded read-only MCP transport. No user-selected paths or text rights."""
import json
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from . import liturgy
from .bible_read import BibleReadApi, read_connection
from .read_api import reading_plan, translation_id
from .edition_rights import verified_editions

MAX = 256 * 1024
T = {"type": "string", "maxLength": 40}
I = {"type": "integer", "minimum": 1, "maximum": 200}
PAGE = {"offset": {"type": "integer", "minimum": 0, "maximum": 40000},
        "limit": {"type": "integer", "minimum": 1, "maximum": 100}}
TR = {"translation": T}
SPECS = {
    "translations": ({}, []),
    "books": (TR, []),
    "readings": ({**TR, "day": {"type": "string", "format": "date"}, "form": {"enum": ["auto", "ordinary", "proper"]}}, []),
    "verse": ({**TR, **PAGE, "book_id": T, "chapter": I, "first": I, "last": I}, ["book_id", "chapter"]),
    "search": ({**TR, **PAGE, "query": {"type": "string", "maxLength": 160}, "mode": {"enum": ["phrase", "words", "wildcard"]}, "operator": {"enum": ["AND", "OR", "NOT"]}, "testament": {"enum": ["OT", "NT", "DEU"]}, "book_id": T}, ["query"]),
    "analytics": (TR, []),
}

def declarations():
    return [{"name": name, "description": "Read Liturgia " + name,
             "inputSchema": {"type": "object", "properties": props, "required": required, "additionalProperties": False},
             "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": name == "readings"}}
            for name, (props, required) in SPECS.items()]

def cached_plan(day=None, form="auto", translation="spanishdhh"):
    day = liturgy.today() if day is None else date.fromisoformat(day)
    tid = translation_id(translation)
    if form not in ("auto", "ordinary", "proper"):
        raise ValueError("invalid_form")
    path = liturgy.cache_dir() / (day.isoformat() + ".json")
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX + 1)
        if len(raw) > MAX:
            raise ValueError("cache_too_large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("invalid_cache")
        stamp = datetime.fromisoformat(data["retrieved_at"])
        now = datetime.now(timezone.utc)
        age = (now - stamp).total_seconds()
        historical = day < now.astimezone(liturgy.TZ).date()
        # An archived celebration does not expire at the next midnight/TTL.
        # Explicit stale markers and future timestamps remain suspect.
        data["stale"] = bool(data.get("stale")) or age < 0 or (not historical and age >= liturgy.TTL)
        return reading_plan(day, data, form=form, translation=tid)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    # A miss is not proof the readings don't exist. Read only the fixed
    # public Ambo reference source; do not mutate the owner cache.
    try:
        data = liturgy.reference_snapshot(day)
        return reading_plan(day, data, form=form, translation=tid)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"schema_version": 1, "date": day.isoformat(), "translation_id": tid,
                "coverage": "unavailable", "status": "cache_unavailable", "stale": False,
                "readings": [], "sources": [], "selected_form": None, "celebration": None}

def attach_passages(plan, api):
    """Expose complete verified ranges only; no silent edition substitution."""
    tid = plan["translation_id"]
    for entry in plan["readings"]:
        if entry["status"] != "reference_available":
            continue
        rows = []
        complete = True
        for r in entry["ranges"]:
            expected = list(range(r["first"], r["last"] + 1))
            actual = []
            offset = 0
            while True:
                try:
                    page = api.verse(r["book_id"], r["chapter"], first=r["first"],
                                     last=r["last"], translation=tid, offset=offset)
                except ValueError:
                    complete = False
                    break
                actual.extend(page["items"])
                next_offset = page["next_offset"]
                if next_offset is None:
                    break
                offset = next_offset
            if not complete or [(v["book_id"], v["chapter"], v["verse"]) for v in actual] != [
                (r["book_id"], r["chapter"], n) for n in expected
            ]:
                complete = False
                break
            rows.extend(actual)
        if not complete:
            entry["status"] = "passage_unavailable"
            if not plan.get("stale"):
                plan["status"] = "partial"
        elif tid in api.text_editions:
            entry["status"] = "text_available"
            entry["verses"] = rows
        else:
            entry["status"] = "reference_only"
    return plan

def call(name, args):
    if not isinstance(name, str) or name not in SPECS or not isinstance(args, dict):
        raise ValueError("invalid_tool")
    props, required = SPECS[name]
    if set(args) - props.keys() or not set(required) <= args.keys():
        raise ValueError("invalid_arguments")
    plan = cached_plan(**args) if name == "readings" else None
    if plan is not None and not plan["readings"]:
        return plan
    try:
        with read_connection(Path.home() / ".local/share/clible/clible.db") as conn:
            # A transaction holds a stable read snapshot while verifying and reading.
            conn.execute("BEGIN")
            tid = translation_id(args.get("translation", "spanishdhh"))
            editions = verified_editions(conn) if name == "translations" or tid == "spablm" else ()
            api = BibleReadApi(conn, verified_text_editions=editions)
            if name == "readings":
                try:
                    return attach_passages(plan, api)
                except ValueError:
                    # Installed edition/book may be missing: retain references explicitly.
                    if not plan.get("stale"):
                        plan["status"] = "partial"
                    for entry in plan["readings"]:
                        entry.pop("verses", None)
                        if entry["status"] in ("reference_available", "text_available"):
                            entry["status"] = "passage_unavailable"
                    return plan
            if name == "analytics":
                books = api.books(**args)
                return {"schema_version": 1, "translation_id": books["translation_id"],
                        "books": len(books["items"]), "chapters": sum(len(b["chapters"]) for b in books["items"])}
            return getattr(api, name)(**args)
    except (OSError, sqlite3.Error, ImportError, RuntimeError):
        if plan is None:
            raise
        # Reference navigation remains usable if the local Bible is offline.
        # Never imply that text or local verse coverage was verified.
        if not plan.get("stale"):
            plan["status"] = "partial"
        for entry in plan["readings"]:
            entry.pop("verses", None)
            if entry["status"] in ("reference_available", "text_available", "reference_only"):
                entry["status"] = "passage_unavailable"
        return plan


def tool_result(value, error=False):
    body = json.dumps(value, ensure_ascii=False)
    if len(body.encode()) > MAX // 2:
        return tool_result({"code": "response_too_large"}, True)
    return {"content": [{"type": "text", "text": body}], "isError": error}

def response(req):
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
    if "id" not in req:
        return None
    reply = {"jsonrpc": "2.0", "id": req["id"]}
    method = req.get("method")
    if method == "initialize":
        result = {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "melquisedec-liturgia", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": declarations()}
    elif method == "tools/call":
        try:
            params = req.get("params")
            if not isinstance(params, dict):
                raise ValueError("invalid_arguments")
            result = tool_result(call(params.get("name"), params.get("arguments", {})))
        except (ValueError, TypeError):
            result = tool_result({"code": "invalid_arguments"}, True)
        except (OSError, sqlite3.Error, ImportError, RuntimeError):
            result = tool_result({"code": "read_unavailable"}, True)
    else:
        return {**reply, "error": {"code": -32601, "message": "Unknown method"}}
    return {**reply, "result": result}

def main():
    while True:
        raw = sys.stdin.buffer.readline(MAX + 1)
        if not raw:
            return 0
        if len(raw) > MAX:
            return 2
        try:
            reply = response(json.loads(raw))
        except (ValueError, UnicodeError):
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid JSON"}}
        if reply is not None:
            print(json.dumps(reply, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    raise SystemExit(main())
