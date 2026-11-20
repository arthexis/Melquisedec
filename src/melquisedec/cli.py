import argparse
import json
import os
import sys
from datetime import date
from . import liturgy

BIBLE = '/home/arthe/.local/bin/bible'


def main():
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
    args = parser.parse_args()
    try:
        result = liturgy.get(getattr(args, 'day', None) or liturgy.today(), refresh=args.command == 'refresh')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result['stale'] else 0
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
