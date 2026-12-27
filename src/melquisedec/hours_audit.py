"""Count civil-date slots in one local, metadata-only Office inventory."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from .hours import HOURS, demo_entries, iso_day

START = date(2023, 12, 3)
END = date(2029, 12, 1)
DAY = timedelta(days=1)


def demo():
    from .hours import DEMO_DAYS
    for day in DEMO_DAYS:
        for entry in demo_entries(day):
            yield {key: entry[key] for key in ('date', 'hour', 'variant')}


def gaps(days, start, end):
    """Inclusive ranges suitable for planning the next metadata import."""
    ranges = []
    cursor = start
    for day in sorted(days):
        if cursor < day:
            ranges.append([cursor.isoformat(), (day - DAY).isoformat()])
        cursor = day + DAY
    if cursor <= end:
        ranges.append([cursor.isoformat(), end.isoformat()])
    return ranges


def audit(rows, *, start=START, end=END):
    if start > end or end == date.max:
        raise ValueError('Intervalo inválido')
    seen = {hour: set() for hour in HOURS}
    variants = {'I': 0, 'II': 0, 'unspecified': 0}
    for number, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict) or set(row) != {'date', 'hour', 'variant'}:
                raise ValueError
            day = iso_day(row['date'])
            hour, variant = row['hour'], row['variant']
            if not start <= day <= end or hour not in HOURS or day in seen[hour]:
                raise ValueError
            if variant is not None and (hour != 'vespers' or variant not in ('I', 'II')):
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError(f'Metadatos inválidos o duplicados en fila {number}') from None
        seen[hour].add(day)
        if hour == 'vespers':
            variants[variant or 'unspecified'] += 1

    days = (end - start).days + 1
    return {
        'schema_version': 1, 'timezone': 'America/Monterrey',
        'start': start.isoformat(), 'end': end.isoformat(), 'days': days,
        'complete_days': len(set.intersection(*seen.values())),
        'empty_days': days - len(set.union(*seen.values())),
        'expected_slots': days * len(HOURS),
        'present_slots': sum(map(len, seen.values())),
        'vespers': variants,
        'hours': {h: {'present': len(found), 'missing_ranges': gaps(found, start, end)}
                  for h, found in seen.items()},
    }


def unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError('Campo duplicado')
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--metadata', type=Path, help='Inventario JSONL local')
    source.add_argument('--demo', action='store_true')
    parser.add_argument('--start', type=iso_day, default=START)
    parser.add_argument('--end', type=iso_day, default=END)
    args = parser.parse_args()
    try:
        if args.demo:
            report = audit(demo(), start=args.start, end=args.end)
        else:
            with args.metadata.open(encoding='utf-8') as stream:
                rows = (json.loads(line, object_pairs_hook=unique_fields) for line in stream)
                report = audit(rows, start=args.start, end=args.end)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError):
        parser.error('No se pudo leer el inventario JSONL')
    except ValueError as exc:
        parser.error(str(exc))
    report['source'] = 'synthetic' if args.demo else 'local_metadata'
    print(json.dumps(report))


if __name__ == '__main__':
    main()
