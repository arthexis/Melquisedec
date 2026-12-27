"""Divine Office metadata and synthetic examples. No live text provider."""
from dataclasses import dataclass
from datetime import date
from typing import Callable, Iterable

HOURS = (
    'invitatory', 'office_of_readings', 'lauds', 'terce',
    'sext', 'none', 'vespers', 'compline',
)
DEMO_DAYS = (date(2026, 12, 24), date(2026, 12, 25))


def iso_day(value):
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError('Se requiere AAAA-MM-DD')
    return day


def add_parser(sub):
    parser = sub.add_parser('hours', help='Liturgia de las Horas (proveedor desactivado)')
    actions = parser.add_subparsers(dest='action', required=True)
    for action in ('today', 'date', 'coverage'):
        command = actions.add_parser(action)
        if action == 'date':
            command.add_argument('day', type=iso_day)
        if action != 'coverage':
            command.add_argument('hour', nargs='?', choices=HOURS)
        command.add_argument('--demo', action='store_true',
                             help='Solo ejemplos sintéticos del 24 y 25 de diciembre de 2026')


def project(day, entries, selected=None):
    """Validate the full day's metadata before projecting one canonical hour."""
    if selected is not None and selected not in HOURS:
        raise ValueError('Hora desconocida')
    by_hour = {}
    for entry in entries:
        if not isinstance(entry, dict) or not {'hour', 'date', 'variant', 'blocks'} <= entry.keys():
            raise ValueError('Registro incompleto')
        blocks = entry['blocks']
        if not isinstance(blocks, list) or not blocks or any(
            not isinstance(block, dict) or any(
                not isinstance(block.get(field), str) or not block[field].strip()
                for field in ('kind', 'text')
            ) for block in blocks
        ):
            raise ValueError('Bloques incompletos')
        key = entry['hour']
        if key not in HOURS or key in by_hour:
            raise ValueError('Hora desconocida o duplicada')
        if entry['date'] != day.isoformat():
            raise ValueError('Fecha de oración incorrecta')
        variant = entry['variant']
        if variant is not None and (key != 'vespers' or variant not in ('I', 'II')):
            raise ValueError('Variante de Vísperas incorrecta')
        by_hour[key] = entry
    return {
        'hours': [by_hour[h] for h in HOURS if h in by_hour and selected in (None, h)],
        'missing': [h for h in HOURS if h not in by_hour],
    }


def demo_entries(day):
    for key in HOURS:
        variant = None
        if key == 'vespers':
            variant = 'I' if day == DEMO_DAYS[0] else 'II'
        yield {
            'date': day.isoformat(), 'hour': key, 'variant': variant,
            'blocks': [{'kind': 'example', 'text': f'Ejemplo ficticio de {key}'}],
        }


@dataclass(frozen=True)
class OfficeSource:
    """Local adapter selected by application code, never by request parameters."""
    source_id: str
    edition: str
    revision: str
    dates: tuple[date, ...]
    read: Callable[[date], Iterable[dict]]

    def __post_init__(self):
        if not all(isinstance(v, str) and v.strip()
                   for v in (self.source_id, self.edition, self.revision)):
            raise ValueError('Falta procedencia')
        if any(type(d) is not date for d in self.dates) or tuple(sorted(set(self.dates))) != self.dates:
            raise ValueError('Calendario inválido')

    def resolve(self, day, selected=None):
        """Classify before filtering. A missing selection cannot erase a partial day."""
        try:
            entries = list(self.read(day)) if day in self.dates else []
            view = project(day, entries, selected)
            for entry in entries:
                if set(entry) != {'date', 'hour', 'variant', 'blocks'} or any(
                    set(block) != {'kind', 'text'} for block in entry['blocks']
                ):
                    raise ValueError('Campos desconocidos')
        except (OSError, ValueError, TypeError, RuntimeError):
            return self._result(day, selected, 'invalid', project(day, (), selected))
        status = 'unavailable' if not entries else 'incomplete' if view['missing'] else 'complete'
        return self._result(day, selected, status, view)

    def _result(self, day, selected, status, view):
        return dict(source=self.source_id, edition=self.edition, revision=self.revision,
                    timezone='America/Monterrey', date=day.isoformat(),
                    requested_hour=selected, status=status, **view)


DEMO = OfficeSource('synthetic', 'MX-example', '1', DEMO_DAYS, demo_entries)


def query(args, today):
    # v1 may expose only the built-in fixture, and only for complete days.
    source = DEMO if args.demo else None
    result = {
        'schema_version': '1.0',
        'source': 'synthetic' if source else None,
        'status': 'synthetic' if source else 'provider_disabled',
        'timezone': 'America/Monterrey',
    }
    if args.action == 'coverage':
        dates = [d.isoformat() for d in source.dates
                 if source.resolve(d)['status'] == 'complete'] if source else []
        if source and not dates:
            result['status'] = 'unavailable'
        return dict(result, dates=dates, hour_ids=list(HOURS))
    day = today() if args.action == 'today' else args.day
    view = project(day, (), args.hour)
    if source:
        resolved = source.resolve(day, args.hour)
        if resolved['status'] == 'complete':
            view = {key: resolved[key] for key in ('hours', 'missing')}
        else:
            result['status'] = 'unavailable'
    return dict(result, date=day.isoformat(), requested_hour=args.hour, **view)


def federated(name, args, today):
    """Translate validated MCP arguments to the CLI model without external I/O."""
    from types import SimpleNamespace

    demo = args.get('demo', False)
    if type(demo) is not bool or ('hour' in args and args['hour'] not in HOURS):
        raise ValueError('invalid_arguments')
    if 'day' in args and not isinstance(args['day'], str):
        raise ValueError('invalid_arguments')
    action = 'coverage' if name == 'hours_coverage' else 'today'
    if 'day' in args:
        action = 'date'
    request = SimpleNamespace(action=action, demo=demo, hour=args.get('hour'),
                              day=iso_day(args['day']) if 'day' in args else None)
    # liturgia-read uses integer schema versions. Keep the CLI wire format stable.
    return dict(query(request, today), schema_version=1)
