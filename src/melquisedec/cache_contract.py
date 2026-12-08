"""Shared metadata-only cache validation and freshness contract."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

MAX_CACHE = 256 * 1024
TZ = ZoneInfo("America/Monterrey")
ROLES = ("first", "psalm", "second", "acclamation", "gospel")
PRAYERS = ("entrance_antiphon", "collect", "offerings", "communion_antiphon",
           "postcommunion", "preface")

def second_required(day, data):
    """Sundays and solemnities require a second reading in the ordinary Mass."""
    rank = data.get("rank") or (data.get("celebration") or {}).get("rank") or {}
    code = rank.get("code", "") if isinstance(rank, dict) else rank
    return day.weekday() == 6 or str(code).casefold() == "solemnity"


def validate_reference_status(status, readings):
    if (not isinstance(status, dict)
            or any(k not in ROLES or v != "malformed" or readings.get(k) is not None
                   for k, v in status.items())):
        raise ValueError("invalid_reference_status")


def load(path, day, now, ttl):
    with path.open("rb") as stream:
        raw = stream.read(MAX_CACHE + 1)
    if len(raw) > MAX_CACHE:
        raise ValueError("cache_too_large")
    data = json.loads(raw)
    if (not isinstance(data, dict) or data.get("schema_version") != "1.0"
            or data.get("date") != day.isoformat() or data.get("calendar") != "mexico"
            or data.get("timezone") != str(TZ) or type(data.get("stale")) is not bool
            or not isinstance(data.get("celebration"), dict)
            or not isinstance(data.get("season"), dict)
            or not isinstance(data.get("warnings"), list)
            or not all(isinstance(w, str) for w in data["warnings"])
            or not isinstance(data.get("sources"), list) or not data["sources"]
            or not all(isinstance(s, dict) and isinstance(s.get("url"), str)
                       and isinstance(s.get("name"), str) for s in data["sources"])):
        raise ValueError("invalid_cache")
    title = data["celebration"].get("title")
    if title is not None and not isinstance(title, dict):
        raise ValueError("invalid_celebration_title")
    stamp = datetime.fromisoformat(data["retrieved_at"])
    if stamp.tzinfo is None or now.tzinfo is None or stamp > now:
        raise ValueError("invalid_cache_timestamp")
    readings = data.get("readings")
    prayers = data.get("mass_prayers")
    if (not isinstance(readings, dict) or set(readings) != set(ROLES)
            or not isinstance(prayers, dict) or set(prayers) != set(PRAYERS)
            or any(v is not None for v in prayers.values())
            or data.get("psalm_response") is not None):
        raise ValueError("invalid_cache_readings")
    for value in readings.values():
        if value is not None and (not isinstance(value, dict)
                or not isinstance(value.get("citation"), str)
                or not value["citation"].strip() or value.get("text") is not None):
            raise ValueError("invalid_cache_reference")
    validate_reference_status(data.get("reading_reference_status", {}), readings)
    coverage = data.get("coverage", {})
    if not isinstance(coverage, dict):
        raise ValueError("invalid_cache_coverage")
    if 2028 <= day.year <= 2100:
        if (coverage.get("completeness") != "calendar_only"
                or coverage.get("lectionary") != "unavailable"
                or any(v is not None for v in readings.values())
                or data.get("official_metadata") is not None
                or data.get("reading_options") is not None):
            raise ValueError("invalid_calendar_only")
    elif 2026 <= day.year <= 2027:
        if (coverage.get("completeness", "partial") != "partial"
                or any(readings[k] is None for k in ("first", "psalm", "gospel"))):
            raise ValueError("invalid_reference_cache")
        official = data.get("official_metadata")
        if official is not None:
            if (not isinstance(official, dict)
                    or official.get("verified_date") != day.isoformat()
                    or official.get("text_reuse_permitted") is not False
                    or not isinstance(official.get("readings"), dict)
                    or set(official["readings"]) != set(ROLES)
                    or any(v is not None and (not isinstance(v, str) or not v.strip())
                           for v in official["readings"].values())):
                raise ValueError("invalid_official_metadata")
            validate_reference_status(official.get("reading_reference_status", {}), official["readings"])
        options = data.get("reading_options")
        if options is not None and (official is None or official.get("readings_form") != "proper"
                or options != {"ambo_ordinary": readings, "guadalajara_proper": official["readings"]}):
            raise ValueError("invalid_reading_options")
    else:
        raise ValueError("unsupported_year")
    # The historical archive is not made stale merely by the passage of time.
    historical = day < now.astimezone(TZ).date()
    fresh = not data["stale"] and (historical or (now - stamp).total_seconds() < ttl)
    return data, fresh
