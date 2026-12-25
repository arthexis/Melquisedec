import argparse
import json
import os
import sys
from datetime import date
from . import liturgy

BIBLE = '/home/arthe/.local/bin/bible'


def main():
    if sys.argv[1:3] == ['bible', 'stream']:
        from .bible_stream import main as stream_main
        return stream_main(sys.argv[3:])
    if len(sys.argv) > 1 and sys.argv[1] == 'bible':
        try:
            os.execv(BIBLE, [BIBLE, *sys.argv[2:]])
        except OSError as exc:
            print(f'Cannot run the existing bible command: {exc.strerror}', file=sys.stderr)
            return 1
    parser = argparse.ArgumentParser(description='Referencias litúrgicas de México y puente bíblico')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('today', help='consultar hoy en America/Monterrey')
    dated = sub.add_parser('date', help='consultar fecha ISO')
    dated.add_argument('day', type=date.fromisoformat)
    refresh = sub.add_parser('refresh', help='actualizar hoy o una fecha ISO')
    refresh.add_argument('day', nargs='?', type=date.fromisoformat)
    sub.add_parser('bible', help='delegar al comando bible existente')
    readings = sub.add_parser('readings', help='mostrar lecturas con Biblia local')
    readings.add_argument('--date', type=date.fromisoformat, dest='day')
    readings.add_argument('--form', choices=('auto', 'proper', 'ordinary'), default='auto')
    readings.add_argument('-t', '--translation', default='spanishdhh')
    from . import hours
    hours.add_parser(sub)
    args = parser.parse_args()
    try:
        if args.command == 'hours':
            result = hours.query(args, liturgy.today)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result['status'] == 'synthetic' else 1
        if args.command == 'readings':
            from .daily_text import display
            return display(getattr(args,'day',None), form=args.form, translation=args.translation)
        result = liturgy.get(getattr(args, 'day', None) or liturgy.today(), refresh=args.command == 'refresh')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result['stale'] else 0
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
