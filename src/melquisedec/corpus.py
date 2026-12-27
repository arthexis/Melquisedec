"""Offline six-year Mass reading experiment. No service, network or cache access."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

START = date(2023, 12, 3)
STOP = date(2029, 12, 2)
DAYS = (STOP - START).days
SERVICES = {"mass.day", "mass.evening", "mass.first", "mass.easter-vigil", "rite.passion"}
THEMES = ("recognition", "fear", "reassurance")
# Literal cues, deliberately independent of feast, book, and citation.
RECOGNITION = re.compile(
    r"\b(?:recogniz(?:e[ds]?|ing)|realized that|came to (?:himself|his senses)|"
    r"(?:their|his|her) eyes were opened|now i know|then they understood)\b"
)
FEAR = re.compile(
    r"\b(?:fear(?:s|ed|ful|ing)?|afraid|frightened|terrified|terror|panic|"
    r"dread(?:ed)?|anxious|anxiety|worr(?:y|ied)|troubled|trembl(?:e|ed|ing))\b"
)
COMFORT = re.compile(
    r"\b(?:neither let it be fearful|(?:do not|don't|don’t|never) (?:be (?:afraid|anxious|troubled|frightened|terrified)|"
    r"fear|worry)|fear not|be (?:not afraid|of good cheer|of good courage|strong and courageous)|"
    r"(?:let not your heart|don't let your heart|don’t let your heart) be troubled|"
    r"peace (?:be (?:to|with) you|i (?:leave|give))|take (?:heart|courage)|"
    r"i am with you|i will (?:help you|never leave you))\b"
)
NEGATED = re.compile(r"\b(?:kept from|not|no|never|without|neither|didn't|didn’t|don't|don’t) (?:be |to |any )?$")


def cues(text):
    text = " ".join(text.lower().split())
    comfort = COMFORT.search(text)
    rest = COMFORT.sub(" ", text)

    def positive(pattern, value):
        return any(not NEGATED.search(value[:m.start()]) for m in pattern.finditer(value))

    return positive(RECOGNITION, text), positive(FEAR, rest), bool(comfort)


def clean_usfm(text):
    text = re.sub(r"\\(f|x) .*?\\\1\*", "", text)
    text = text.replace(r"\+w", r"\w")
    text = re.sub(r'\\w ([^|]+)\|[^\\]+\\w\*', r"\1", text)
    return re.sub(r"\\\w+\*? ?", "", text)


def verses(folder):
    """Read the pinned WEB Catholic USFM files, dropping footnotes and headings."""
    bible = {}
    for path in sorted(folder.glob("*eng-web-c.usfm")):
        book = path.name[3:6]
        chapters = bible[book] = {}
        current = []
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("\\c "):
                chapter = chapters[int(line.split()[1])] = {}
                current = []
            elif line.startswith("\\v "):
                _, number, value = line.split(" ", 2)
                bounds = list(map(int, number.split("-")))
                current = range(bounds[0], bounds[-1]+1)
                for v in current:
                    chapter[v] = clean_usfm(value)
            elif re.match(r"^\\(?:q\d|p|m|li1|pi1|mi|pc) ", line):
                for v in current:
                    chapter[v] += " " + clean_usfm(line)
    if len(bible) != 73:
        raise ValueError("Expected the 73 WEB Catholic USFM books")
    return bible


# Differences between lectionary numbering and this particular WEB edition.
TITLES = {3,4,5,6,7,8,9,12,13,18,19,20,21,22,30,31,34,36,38,39,40,41,42,
          44,45,46,47,48,49,53,55,56,57,58,59,61,62,63,64,65,67,68,69,70,
          75,76,77,80,81,83,84,85,88,89,92,102,108,140,142}


def web_address(book, c, v):
    if book == "PSA":
        offset = 2 if c in {51,52,54,60} else int(c in TITLES)
        return c, v-offset
    if (book, c) == ("ROM", 16) and v >= 25:
        return 14, v-1
    if (book, c) == ("MAL", 3) and v >= 19:
        return 4, v-18
    if (book, c) == ("JOL", 4):
        return 3, v
    if (book, c) == ("ZEC", 2):
        return (1, v+17) if v <= 4 else (2, v-4)
    if (book, c) == ("JON", 2) and v == 1:
        return 1, 17
    if (book, c) in {("GEN",32), ("HOS",14), ("JON",2)}:
        return c, v-1
    return c, v


def passage(bible, citation):
    result = {}
    for span in citation.split(";"):
        book, c, v, end_c, end_v = re.fullmatch(
            r"(\w{3}) (\d+):(\d+)[a-z]*-(\d+):(\d+)[a-z]*", span
        ).groups()
        chapters = bible[{"DAN": "DAG", "EST": "ESG"}.get(book, book)]
        for i in range(int(c), int(end_c)+1):
            first = int(v) if i == int(c) else 1
            last = int(end_v) if i == int(end_c) else (16 if (book, i) == ("JON", 1) else max(chapters[i]))
            for j in range(first, last+1):
                ec, ev = web_address(book, i, j)
                if ev <= 0 and book == "PSA":
                    continue
                value = chapters[ec][ev].strip()
                if not value:
                    continue  # numbered textual omission in this edition
                result[f"{book} {i}:{j}"] = value
    if not result:
        raise ValueError(citation)
    return result


# Interpretive Gospel pilot. One anchor per recognition scene, including retellings.
# Does not use the liturgical date. Published separately from lexical hits for audit.
SCENES = {
    "MAT 14:33": "disciples confess after storm",
    "MAT 16:16": "Peter identifies Jesus",
    "MAT 17:13": "disciples understand the reference to John",
    "MAT 26:75": "Peter remembers the prediction",
    "MAT 27:54": "centurion and companions confess",
    "MRK 8:29": "Peter identifies Jesus",
    "MRK 14:72": "Peter remembers the prediction",
    "MRK 15:39": "centurion confesses",
    "LUK 2:30": "Simeon perceives salvation",
    "LUK 5:8": "Peter recognizes his own condition",
    "LUK 9:20": "Peter identifies Jesus",
    "LUK 15:17": "son comes to himself",
    "LUK 22:61": "Peter remembers the prediction",
    "LUK 23:47": "centurion recognizes innocence",
    "LUK 24:8": "women remember the prediction",
    "LUK 24:31": "Emmaus recognition",
    "LUK 24:45": "disciples understand Scripture",
    "JHN 1:49": "Nathanael identifies Jesus",
    "JHN 2:22": "disciples recall the temple saying",
    "JHN 4:19": "Samaritan woman recognizes a prophet",
    "JHN 4:42": "townspeople understand for themselves",
    "JHN 9:38": "healed man professes belief",
    "JHN 11:27": "Martha identifies Jesus",
    "JHN 12:16": "disciples understand retrospectively",
    "JHN 20:8": "disciple sees and believes",
    "JHN 20:16": "Mary recognizes Jesus",
    "JHN 20:28": "Thomas recognizes Jesus",
    "JHN 21:7": "disciple recognizes Jesus on shore",
}


def annotate(raw, bible):
    days = defaultdict(list)
    for row in csv.DictReader(raw, delimiter="\t"):
        primary = row["service"] in SERVICES and row["form"] == "1"
        row["primary"] = int(primary)
        try:
            hits = {ref: cues(value) for ref, value in passage(bible, row["citation"]).items()}
        except KeyError:
            hits = {}
        row["scene"] = ";".join(ref for ref in hits if ref in SCENES and row["slot"] == "gospel")
        row["first_cue"] = next(
            ("both" if f and c else "fear" if f else "reassurance"
             for _, f, c in hits.values() if f or c), ""
        )
        row["mapped"] = int(bool(hits))
        for i, name in enumerate(THEMES):
            row[name] = ";".join(ref for ref, flags in hits.items() if flags[i])
        days[row["date"]].append(row)
    if list(days) != [(START + timedelta(days=i)).isoformat() for i in range(DAYS)]:
        raise ValueError("Missing, unordered or unexpected date")
    for day, rows in days.items():
        main = [r for r in rows if r["primary"]]
        counts = Counter(r["slot"] for r in main)
        if (counts["gospel"] != 1 or counts["first_reading"] != 1 or not counts["psalm"]
                or len({r["service_id"] for r in main}) != 1):
            raise ValueError(f"Incomplete primary selection on {day}")
    return days


def within_gospel(rows):
    """Condition on each distinct Gospel's verses, randomize verse order exactly."""
    outcomes = Counter()
    seen = set()
    distribution = [1.0]
    for row in rows:
        if row["slot"] != "gospel" or row["citation"] in seen:
            continue
        seen.add(row["citation"])
        if not row["fear"] or not row["reassurance"]:
            continue
        fear = row["fear"].split(";")
        relief = row["reassurance"].split(";")
        outcomes[row["first_cue"]] += 1
        # The first marked verse is uniform over the union in a random order.
        p = len(set(fear) - set(relief)) / len(set(fear) | set(relief))
        new = [0.0] * (len(distribution) + 1)
        for k, weight in enumerate(distribution):
            new[k] += (1-p)*weight
            new[k+1] += p*weight
        distribution = new
    return {
        "unique_with_both": sum(outcomes.values()),
        "observed": dict(outcomes),
        "expected_fear_first": sum(k*w for k,w in enumerate(distribution)),
        "p_upper_fear_first": sum(distribution[outcomes["fear"]:]),
    }


def summarize(days, trials, seed):
    """Two blocked randomizations and one unrestricted reading shuffle."""
    import numpy as np

    if trials < 1:
        raise ValueError("Positive trial count required")
    records = [r for rows in days.values() for r in rows]
    rows = [r for r in records if r["primary"]]
    if any(not r["mapped"] for r in rows):
        raise ValueError("Unmapped primary readings; inspect annotations")
    dates = list(days)
    index = {day: i for i, day in enumerate(dates)}
    seasons = np.array([days[d][0]["season"].split(".")[-1] for d in dates])
    easter = seasons == "easter"
    gospel = np.array([i for i, r in enumerate(rows) if r["slot"] == "gospel"])
    day_id = np.array([index[r["date"]] for r in rows])
    flags = (*THEMES, "scene")
    codes = np.array([sum(1 << i for i, key in enumerate(flags) if r[key])
                      for r in rows], dtype=np.uint8)
    starts = np.flatnonzero(np.r_[True, np.diff(day_id) != 0])

    def unpack(values):
        return [(values & bit) != 0 for bit in (1, 2, 4, 8)]

    def measures(values):
        word, fear, comfort, scene = unpack(values[:, gospel])
        _, any_fear, any_comfort, _ = unpack(np.bitwise_or.reduceat(values, starts, axis=1))
        return {
            "easter_gospel_scene": (scene & easter).sum(1),
            "easter_gospel_recognition_word": (word & easter).sum(1),
            "easter_gospel_fear": (fear & easter).sum(1),
            "easter_gospel_reassurance": (comfort & easter).sum(1),
            "gospel_adjacent_scenes": (scene[:, :-1] & scene[:, 1:]).sum(1),
            "gospel_fear_then_reassurance": (fear[:, :-1] & comfort[:, 1:]).sum(1),
            "gospel_reassurance_then_fear": (comfort[:, :-1] & fear[:, 1:]).sum(1),
            "day_fear_then_reassurance": (any_fear[:, :-1] & any_comfort[:, 1:]).sum(1),
            "day_reassurance_then_fear": (any_comfort[:, :-1] & any_fear[:, 1:]).sum(1),
            "day_fear_and_reassurance": (any_fear & any_comfort).sum(1),
        }

    result = {
        "dates": len(days), "forms": len(records), "primary": len(rows),
        "patches": dict(Counter(r["patch"] for r in rows if r["patch"])),
        "unmapped": sum(not r["mapped"] for r in records),
        "unique_gospels": len({rows[i]["citation"] for i in gospel}),
        "years": dict(Counter(r["sunday"] + r["weekday"] for r in rows if r["slot"] == "gospel")),
        "trials": trials, "seed": seed, "numpy": np.__version__, "seasons": {},
        "within_gospel": within_gospel(rows), "comparisons": {}, "scene_catalog": SCENES,
    }
    for season in sorted(set(seasons.tolist())) + ["all"]:
        mask = seasons == season if season != "all" else np.ones(len(days), bool)
        result["seasons"][season] = {"days": int(mask.sum())}
        for name, values in (("gospel", codes[gospel]), ("day", np.bitwise_or.reduceat(codes, starts))):
            result["seasons"][season][name] = {
                key: int((mask & field).sum()) for key, field in zip(flags, unpack(values))
            }

    observed = measures(codes[None, :])
    for model in ("slot", "season_slot_sunday", "unique_gospel"):
        rng = np.random.default_rng(seed)
        groups = defaultdict(list)
        for i, r in enumerate(rows):
            key = (r["slot"],)
            if model == "season_slot_sunday":
                key += (r["season"], date.fromisoformat(r["date"]).weekday() == 6)
            groups[key].append(i)
        # Keep each repeated Gospel together in the sensitivity analysis.
        _, first, inverse = np.unique([rows[i]["citation"] for i in gospel],
                                      return_index=True, return_inverse=True)
        samples = defaultdict(list)
        for offset in range(0, trials, 64):
            n = min(64, trials-offset)
            batch = np.tile(codes, (n, 1))
            if model == "unique_gospel":
                perm = rng.permuted(np.tile(codes[gospel[first]], (n, 1)), axis=1)
                batch[:, gospel] = perm[:, inverse]
            else:
                for indices in groups.values():
                    batch[:, indices] = rng.permuted(batch[:, indices], axis=1)
            for name, count in measures(batch).items():
                if model == "unique_gospel" and name.startswith("day_"):
                    continue
                if model == "season_slot_sunday" and name.startswith("easter_"):
                    continue
                samples[name].extend(count.tolist())
        output = result["comparisons"][model] = {}
        for name, counts in samples.items():
            actual = int(observed[name][0])
            output[name] = {
                "observed": actual, "mean": round(float(np.mean(counts)), 3),
                "null95": np.percentile(counts, [2.5,97.5], method="nearest").tolist(),
                "p_upper": (1 + sum(x >= actual for x in counts)) / (trials + 1),
            }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references", type=Path)
    parser.add_argument("usfm", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--trials", type=int, default=9999)
    parser.add_argument("--seed", type=int, default=314159)
    args = parser.parse_args()
    raw = args.references.read_bytes()
    if args.references.suffix == ".gz":
        raw = gzip.decompress(raw)
    books = sorted(args.usfm.glob("*eng-web-c.usfm"))
    digest = hashlib.sha256()
    for path in books:
        digest.update(path.read_bytes())
    if digest.hexdigest() != "4dba4055e030f2cfafb8022c7986769d887b6bbd5371803a349feb0834ccc7c2":
        parser.error("Expected pinned WEB Catholic USFM input, see docs/corpus.md")
    days = annotate(io.StringIO(raw.decode("utf8")), verses(args.usfm))
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "annotations.tsv").open("w", encoding="utf8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=days[START.isoformat()][0], delimiter="\t")
        writer.writeheader()
        for rows in days.values():
            writer.writerows(rows)
    result = summarize(days, args.trials, args.seed)
    result["references_sha256"] = hashlib.sha256(raw).hexdigest()
    result["webc_sha256"] = digest.hexdigest()
    (args.output / "analysis.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    main()
