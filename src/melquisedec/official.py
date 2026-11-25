"""Bounded factual metadata from the public Guadalajara daily missal page.

Never persist the source HTML or reproduce Mass prayers / scriptural texts.
The monthly day URLs are recycled; a date mismatch means NO verification.
"""
from datetime import datetime
from html.parser import HTMLParser
import re
from urllib.request import Request, urlopen
from .liturgy import TZ

MONTHS = ('enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre')
SOURCE = 'https://www.arquidiocesisgdl.org/lectura_dia{}.php'
SECTIONS = {
    'entrance_antiphon': 'ANTÍFONA DE ENTRADA',
    'collect': 'ORACIÓN COLECTA',
    'offerings': 'ORACIÓN SOBRE LAS OFRENDAS',
    'communion_antiphon': 'ANTÍFONA DE LA COMUNIÓN',
    'postcommunion': 'ORACIÓN DESPUÉS DE LA COMUNIÓN',
    'preface': 'PREFACIO',
}

class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'): self.hidden += 1
    def handle_endtag(self, tag):
        if tag in ('script','style') and self.hidden: self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden:
            part = ' '.join(data.split())
            if part: self.parts.append(part)

def fetch(url):
    request = Request(url, headers={'User-Agent': 'Melquisedec/0.2 metadata-only'})
    with urlopen(request, timeout=9) as response:
        blob = response.read(200001)
    if len(blob) > 200000:
        raise ValueError('Official HTML exceeds bounded limit')
    return blob.decode('utf-8', 'replace')

def citation(text):
    # Factual book/chapter/verse reference; discard copyrighted surrounding prose.
    match = re.search(r'\b([A-ZÁÉÍÓÚa-záéíóúñ]+)\s+(\d{1,3})\s*,\s*(\d{1,3}(?:[-–]\d{1,3})?(?:[.]\s*\d{1,3}(?:[-–]\d{1,3})?)*)', text[:350])
    if not match:
        return None
    # A partial verse or an unsupported continuation must not be silently truncated.
    tail = text[match.end():]
    if re.match(r'(?:[A-Za-z0-9]|\s*[-–,;.:]\s*\d)', tail):
        return None
    book = match.group(1)
    if book.lower() == 'macabeos':
        before = text[:match.start()].lower()
        explicit = re.search(r'\b([1-4])\s*$', before)
        ordinal = re.search(r'\b(primer|primero|segundo|tercer|tercero|cuarto)\s+libro\b', before)
        numbers = {'primer':'1', 'primero':'1', 'segundo':'2', 'tercer':'3', 'tercero':'3', 'cuarto':'4'}
        a = explicit.group(1) if explicit else None
        b = numbers[ordinal.group(1)] if ordinal else None
        if not (a or b) or (a and b and a != b):
            return None
        book = (a or b) + ' Macabeos'
    if book.lower() in ('corintios','tesalonicenses','timoteo','pedro','juan'):
        before = text[:match.start()].lower()
        if 'primera carta' in before: book = '1 ' + book.title()
        elif 'segunda carta' in before: book = '2 ' + book.title()
    return book + ' ' + match.group(2) + ', ' + match.group(3).replace('. ', '.')

def parse(html, day, url):
    parser = Text()
    parser.feed(html)
    marker = f'{day.day} de {MONTHS[day.month-1]} del {day.year}'
    try:
        start = parser.parts.index(marker)
    except ValueError:
        raise ValueError('Official page does not confirm requested month and year')
    parts = parser.parts[start+1:]
    if 'Lectura de día' in parts: parts = parts[:parts.index('Lectura de día')]
    headings = {k: any(x.startswith(v) for x in parts) for k,v in SECTIONS.items()}
    def following(label):
        for i,x in enumerate(parts):
            if x == label:
                return ' '.join(parts[i+1:i+3])
        return ''
    def prefixed(label):
        return next((x for x in parts if x.startswith(label)), '')
    def heading_reference(label):
        # Keep a reference only; never cache arbitrary prose appended to a heading.
        value = prefixed(label)[len(label):].strip()
        match = re.fullmatch(r'(?:del\s+)?(?:salmo|sal|lc|lucas|jn|juan)\s+\d{1,3}(?:\s*[, :]\s*\d{1,3}(?:[-–]\d{1,3})?(?:[.,]\s*\d{1,3}(?:[-–]\d{1,3})?)*)?', value, re.IGNORECASE)
        return value if match else None
    header_parts = []
    for item in parts[:4]:
        if any(item.startswith(section) for section in SECTIONS.values()) or item in ('PRIMERA LECTURA', 'EVANGELIO'):
            break
        header_parts.append(item)
    heading = ' '.join(header_parts)[:240]
    header = heading.lower()
    readings = {
        'first': citation(following('PRIMERA LECTURA')),
        'psalm': heading_reference('SALMO RESPONSORIAL'),
        'second': citation(following('SEGUNDA LECTURA')),
        'acclamation': heading_reference('ACLAMACIÓN ANTES DEL EVANGELIO'),
        'gospel': citation(following('EVANGELIO'))
    }
    if not readings['first'] or not readings['gospel']:
        raise ValueError('Missing essential citation metadata; cannot verify page')
    return {
        'verified_date': day.isoformat(), 'observance_heading': heading or None, 'publisher': 'Arquidiócesis de Guadalajara',
        'url': url, 'scope': 'Guadalajara (not necessarily Monterrey)',
        'readings_form': 'proper' if 'lecturas propias' in header else 'unspecified',
        'readings': readings, 'missal_sections_available': headings,
        'text_rights': 'No redistribution license verified; HTML/text not copied',
        'text_reuse_permitted': False
    }

def observe(day, *, fetcher=fetch, local_day=None):
    local_day = local_day or datetime.now(TZ).date()
    if (day.year, day.month) != (local_day.year, local_day.month):
        return None   # day.php URLs are reused every month; cannot verify archival date
    url = SOURCE.format(day.day)
    return parse(fetcher(url), day, url)
