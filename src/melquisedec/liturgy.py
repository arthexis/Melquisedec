"""Mexico liturgical references, with a bounded, last-good disk cache."""
import copy
import json
import os
import tempfile
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
from zoneinfo import ZoneInfo
from .cache_contract import load as load_cache, second_required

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
    reference_status = {}
    seen = set()
    for item in entries:
        if not isinstance(item, dict) or not isinstance(item.get('id'), str):
            raise ValueError('Invalid reading')
        key = FIELDS.get(item['id'])
        if key:
            if key in seen:
                raise ValueError('Duplicate reading; cannot safely choose an option')
            seen.add(key)
            citation = item.get('citation')
            if not isinstance(citation, str) or not citation.strip():
                reference_status[key] = 'malformed'
                continue
            readings[key] = {'citation': citation, 'text': None, 'url': None}
        else:
            unknown.append(item['id'])
    if any(readings[k] is None for k in ('first', 'psalm', 'gospel')):
        raise ValueError('Missing required reading references')
    warnings = ['Fuente de terceros; no es una publicación oficial de la CEM.', 'Textos, respuesta del salmo, aclamación y oraciones no disponibles salvo que una fuente autorizada los proporcione.', 'Las referencias pueden ser feriales aunque exista una memoria con lecturas propias; consulte el misal o leccionario local antes de utilizarlas.']
    if second_required(day, {'celebration': celebration}) and readings['second'] is None:
        warnings.append('Segunda lectura requerida: referencia no disponible o malformada.')
    if unknown:
        warnings.append('Elementos del proveedor no interpretados: ' + ', '.join(unknown))
    if raw.get('alternatives'):
        warnings.append('Hay celebraciones alternativas; se conservan sin seleccionar.')
    return {'schema_version': '1.0', 'date': day.isoformat(), 'timezone': str(TZ), 'calendar': 'mexico', 'celebration': celebration, 'rank': celebration.get('rank'), 'season': season, 'color': celebration.get('color'), 'alternatives': raw.get('alternatives', []), 'readings': readings, 'reading_reference_status': reference_status, 'coverage': {'calendar': 'mexico-third-party', 'lectionary': 'third-party-references', 'missal_prayers': 'not-licensed', 'completeness': 'partial'}, 'text_rights': {'full_missal_text': 'not licensed for redistribution', 'copied_content': False}, 'psalm_response': None, 'mass_prayers': {key: None for key in PRAYERS}, 'sources': [{'name': 'ambo-liturgical-calendars', 'url': url, 'license': 'MIT', 'retrieved_at': now.isoformat()}], 'warnings': warnings, 'retrieved_at': now.isoformat(), 'stale': False}


def fetch(url):
    request = Request(url, headers={'User-Agent': 'Melquisedec/0.1'})
    with urlopen(request, timeout=10) as response:
        raw = response.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError('Reference response too large')
    return json.loads(raw)



# MCP date navigation may read the already-approved public reference dataset,
# never fetch arbitrary URLs or write the owner cache.
class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def reference_snapshot(day):
    if not 2026 <= day.year <= 2027:
        raise ValueError('Reference provider coverage is 2026–2027')
    url = f'{BASE}/{day.year}/{day.isoformat()}.json'
    request = Request(url, headers={'User-Agent': 'Melquisedec/0.1'})
    with build_opener(_NoRedirect()).open(request, timeout=3) as response:
        raw = response.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError('Reference response too large')
    return normalize(json.loads(raw), day, url, datetime.now(timezone.utc))


def add_official_metadata(result, day):
    """Add source links and factual refs only, never copyrighted text."""
    result['coverage'] = {'calendar': 'mexico-third-party',
                          'lectionary': 'third-party-references',
                          'missal_prayers': 'not-licensed',
                          'completeness': 'partial'}
    result['text_rights'] = {'full_missal_text': 'not licensed for redistribution',
                            'copied_content': False}
    from .official import observe
    try:
        official = observe(day)
    except (OSError, ValueError, UnicodeError) as exc:
        result['warnings'].append('Guadalajara no se pudo verificar para esta fecha.')
        return result
    if official is None:
        result['warnings'].append('Guadalajara: enlaces diarios reutilizados por mes; fecha no verificable.')
        return result
    result['official_metadata'] = official
    result['sources'].append({'name': official['publisher'], 'url': official['url'],
                              'license': 'full text redistribution not licensed',
                              'scope': official['scope']})
    if official['readings_form'] == 'proper':
        result['reading_options'] = {
            'ambo_ordinary': result['readings'],
            'guadalajara_proper': official['readings']
        }
        result['warnings'].append('Guadalajara publica lecturas PROPIAS; las citas ordinarias de Ambo no deben sustituirlas sin confirmar la elección local.')
    result['warnings'].append('Solo se recuperaron citas y presencia de secciones; ningún texto protegido fue copiado.')
    return result


def get(day, refresh=False, ttl=TTL, directory=None, fetcher=fetch, now=None):
    if day.year >= 2028:
        from .extended import get as get_extended
        return get_extended(day, refresh=refresh, ttl=ttl, directory=directory, now=now)
    if not 2026 <= day.year <= 2027:
        raise ValueError('Provider coverage is documented only for 2026–2027')
    now = now or datetime.now(timezone.utc)
    directory = Path(directory) if directory is not None else cache_dir()
    path = directory / (day.isoformat() + '.json')
    cached = None
    try:
        cached, fresh = load_cache(path, day, now, ttl)
        if not refresh and fresh:
            return cached
    except (OSError, ValueError, KeyError, TypeError, UnicodeError):
        cached = None
    url = f'{BASE}/{day.year}/{day.isoformat()}.json'
    error = None
    for attempt in range(2):
        try:
            result = normalize(fetcher(url), day, url, now)
            if fetcher is fetch:
                result = add_official_metadata(result, day)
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
