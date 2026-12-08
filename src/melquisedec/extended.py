"""Calendar-only fallback. No scriptural or liturgical texts are inferred."""
import copy
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from .cache_contract import load as load_cache
SCRIPT = Path.home() / 'Repos/melquisedec/tools/romcal/calendar.cjs'
READINGS = ('first', 'psalm', 'second', 'acclamation', 'gospel')
PRAYERS = ('entrance_antiphon','collect','offerings','communion_antiphon','postcommunion','preface')

def calculate(day):
    script = os.getenv('MELQUISEDEC_ROMCAL_SCRIPT', str(SCRIPT))
    result = subprocess.run(['node', script, day.isoformat()], capture_output=True,
                            text=True, timeout=20, check=False)
    if result.returncode:
        raise RuntimeError('Mexican calendar engine unavailable; no readings inferred')
    raw = json.loads(result.stdout)
    if raw.get('date') != day.isoformat() or raw.get('calendar') != 'mexico':
        raise ValueError('Mismatched date or calendar')
    return raw

def normalize(raw, day, now):
    if not isinstance(raw, dict) or raw.get('date') != day.isoformat() or raw.get('calendar') != 'mexico':
        raise ValueError('Mismatched date or calendar')
    p = raw['primary']
    if not p.get('name') or not p.get('rank'):
        raise ValueError('Incomplete calendar result')
    rank = {'code': p['rank'].lower(), 'name': {'es': p['rank']}}
    celebration = {'title': {'es': p['name']}, 'rank': rank,
                   'color': (p.get('color') or '').lower() or None}
    return {
        'schema_version': '1.0', 'date': day.isoformat(), 'timezone': 'America/Monterrey',
        'calendar': 'mexico', 'celebration': celebration, 'rank': rank,
        'season': {'code': p.get('season'), 'week': p.get('week')},
        'color': celebration['color'], 'alternatives': raw.get('alternatives', []),
        'readings': {k: None for k in READINGS}, 'psalm_response': None,
        'mass_prayers': {k: None for k in PRAYERS},
        'coverage': {'calendar': 'calculated-mexico', 'lectionary': 'unavailable',
                     'completeness': 'calendar_only'},
        'sources': [{'name': 'romcal/Mexico_Es', 'url': 'https://github.com/romcal/romcal',
                     'license': 'MIT', 'retrieved_at': now.isoformat()}],
        'warnings': ['Calendario calculado, NO misal oficial de la CEM.',
                     'Lecturas, salmos, antífonas y oraciones SIN fuente verificada.',
                     'El valor null no implica que falte una segunda lectura.'],
        'retrieved_at': now.isoformat(), 'stale': False
    }

def get(day, *, directory=None, ttl=86400, now=None, refresh=False, engine=calculate):
    if not 2028 <= day.year <= 2100:
        raise ValueError('Calendar-only provider supports 2028–2100')
    from .liturgy import cache_dir
    now = now or datetime.now(timezone.utc)
    directory = Path(directory) if directory is not None else cache_dir()
    path = directory / (day.isoformat() + '.json')
    cached = None
    try:
        cached, fresh = load_cache(path, day, now, ttl)
        if not refresh and fresh:
            return cached
    except (OSError, KeyError, ValueError, TypeError, UnicodeError):
        cached = None
    try:
        value = normalize(engine(day), day, now)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=directory, prefix='.romcal-')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(value, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        return value
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired) as exc:
        if cached:
            old = copy.deepcopy(cached)
            old['stale'] = True
            old['warnings'].append('Actualización fallida: dato anterior, NO vigente.')
            return old
        raise RuntimeError('No verifiable Mexico calendar for this date') from exc
