"""Mexico liturgical references, with a bounded, last-good disk cache."""
import copy
import json
import os
import tempfile
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

TZ = ZoneInfo('America/Monterrey')
BASE = 'https://cdn.jsdelivr.net/gh/igorlaguiar/ambo-liturgical-calendars@v1/data/v1/ordinary/mexico'
TTL = 24 * 60 * 60
FIELDS = {'first-reading': 'first', 'responsorial-psalm': 'psalm', 'second-reading': 'second', 'gospel-acclamation': 'acclamation', 'gospel': 'gospel'}
PRAYERS = ('entrance_antiphon', 'collect', 'offerings', 'communion_antiphon', 'postcommunion', 'preface')


def today():
    return datetime.now(TZ).date()


def cache_dir():
    return Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache')) / 'melquisedec'


def normalize(raw, day, url, now):
    if not isinstance(raw, dict) or raw.get('date') != day.isoformat() or raw.get('calendar') != 'mexico' or raw.get('form') != 'ordinary':
        raise ValueError('Invalid provider date, calendar, or form')
    celebration = raw.get('celebration')
    season = raw.get('season')
    entries = raw.get('readings')
    if not isinstance(celebration, dict) or not isinstance(season, dict) or not isinstance(entries, list):
        raise ValueError('Incomplete provider response')
    readings = {key: None for key in FIELDS.values()}
    unknown = []
    for item in entries:
        if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not isinstance(item.get('citation'), str) or not item['citation'].strip():
            raise ValueError('Invalid reading')
        key = FIELDS.get(item['id'])
        if key:
            if readings[key] is not None:
                raise ValueError('Duplicate reading; cannot safely choose an option')
            readings[key] = {'citation': item['citation'], 'text': None, 'url': None}
        else:
            unknown.append(item['id'])
    if any(readings[k] is None for k in ('first', 'psalm', 'gospel')):
        raise ValueError('Missing required reading references')
    warnings = ['Fuente de terceros; no es una publicación oficial de la CEM.', 'Textos, respuesta del salmo, aclamación y oraciones no disponibles salvo que una fuente autorizada los proporcione.', 'Las referencias pueden ser feriales aunque exista una memoria con lecturas propias; consulte el misal o leccionario local antes de utilizarlas.']
    if unknown:
        warnings.append('Elementos del proveedor no interpretados: ' + ', '.join(unknown))
    if raw.get('alternatives'):
        warnings.append('Hay celebraciones alternativas; se conservan sin seleccionar.')
    return {'schema_version': '1.0', 'date': day.isoformat(), 'timezone': str(TZ), 'calendar': 'mexico', 'celebration': celebration, 'rank': celebration.get('rank'), 'season': season, 'color': celebration.get('color'), 'alternatives': raw.get('alternatives', []), 'readings': readings, 'psalm_response': None, 'mass_prayers': {key: None for key in PRAYERS}, 'sources': [{'name': 'ambo-liturgical-calendars', 'url': url, 'license': 'MIT', 'retrieved_at': now.isoformat()}], 'warnings': warnings, 'retrieved_at': now.isoformat(), 'stale': False}


def fetch(url):
    request = Request(url, headers={'User-Agent': 'Melquisedec/0.1'})
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def get(day, refresh=False, ttl=TTL, directory=None, fetcher=fetch, now=None):
    if not 2026 <= day.year <= 2027:
        raise ValueError('Provider coverage is documented only for 2026–2027')
    now = now or datetime.now(timezone.utc)
    directory = Path(directory) if directory is not None else cache_dir()
    path = directory / (day.isoformat() + '.json')
    cached = None
    try:
        cached = json.loads(path.read_text(encoding='utf-8'))
        stamp = datetime.fromisoformat(cached['retrieved_at'])
        if cached['date'] != day.isoformat() or cached['calendar'] != 'mexico' or stamp.tzinfo is None:
            raise ValueError('Invalid cache')
        age = (now - stamp).total_seconds()
        if not refresh and 0 <= age < ttl:
            return cached
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        cached = None
    url = f'{BASE}/{day.year}/{day.isoformat()}.json'
    error = None
    for attempt in range(2):
        try:
            result = normalize(fetcher(url), day, url, now)
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd, temp = tempfile.mkstemp(prefix='.liturgy-', dir=directory)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                    json.dump(result, stream, ensure_ascii=False, indent=2)
                os.replace(temp, path)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
            return result
        except (OSError, URLError, ValueError, TypeError, KeyError) as exc:
            error = exc
            if attempt == 0:
                time.sleep(0.2)
    if cached is not None:
        result = copy.deepcopy(cached)
        result['stale'] = True
        result['warnings'].append('No se pudo actualizar; se muestra el último dato válido, no vigente.')
        return result
    raise RuntimeError('No se pudo obtener liturgia ni existe caché válida') from error
