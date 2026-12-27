"""Divine Office metadata and synthetic examples. No live text provider."""
from datetime import date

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


def query(args, today):
    days = DEMO_DAYS if args.demo else ()
    result = {
        'schema_version': '1.0',
        'source': 'synthetic' if args.demo else None,
        'status': 'synthetic' if args.demo else 'provider_disabled',
        'timezone': 'America/Monterrey',
    }
    if args.action == 'coverage':
        return dict(result, dates=[d.isoformat() for d in days], hour_ids=list(HOURS))
    day = today() if args.action == 'today' else args.day
    if args.demo and day not in days:
        result['status'] = 'unavailable'
    entries = demo_entries(day) if day in days else ()
    return dict(result, date=day.isoformat(), requested_hour=args.hour,
                **project(day, entries, args.hour))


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
