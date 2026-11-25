"""Display verified Mass citations using the Bible texts already installed locally.

No Biblical or Missal text is fetched, copied into the cache, or published.
"""
import json
import re
import subprocess
import sys
import unicodedata
from datetime import date
from . import liturgy

CLIBLE = '/home/arthe/.local/bin/bible'  # stable wrapper sets CLIBLE_DATA_DIR
BOOKS = {
    'rev':'Rev','revelation':'Rev','ap':'Rev','apocalipsis':'Rev',
    'ps':'Ps','psalm':'Ps','psalms':'Ps','sal':'Ps','salmo':'Ps',
    'lk':'Luke','lc':'Luke','luke':'Luke','lucas':'Luke',
    'mt':'Matt','matt':'Matt','matthew':'Matt','mateo':'Matt',
    'ez':'Ezek','ezek':'Ezek','ezequiel':'Ezek',
    'zec':'Zech','zech':'Zech','zechariah':'Zech','zac':'Zech','zacarias':'Zech',
    '1 cor':'1 Cor','1co':'1 Cor','1 corintios':'1 Cor',
    '2 cor':'2 Cor','2co':'2 Cor','2 corintios':'2 Cor',
    'jn':'John','john':'John','juan':'John',
    'jer':'Jer','jeremias':'Jer','jeremiah':'Jer',
    'is':'Isa','isa':'Isa','isaiah':'Isa','isaias':'Isa',
    'acts':'Acts','hechos':'Acts','hch':'Acts',
    'rom':'Rom','romanos':'Rom',
    'gen':'Gen','genesis':'Gen','gn':'Gen',
    'ex':'Exod','exodo':'Exod','exodus':'Exod',
    'dt':'Deut','deut':'Deut','deuteronomio':'Deut',
    'heb':'Heb','hebreos':'Heb',
    'philip':'Phil','phil':'Phil','filipenses':'Phil',
    'col':'Col','colosenses':'Col',
    'gal':'Gal','galatas':'Gal',
    '1 pet':'1 Pet','1 pedro':'1 Pet','1 pe':'1 Pet',
    '2 pet':'2 Pet','2 pedro':'2 Pet','2 pe':'2 Pet',
    'dan':'Dan','daniel':'Dan',
    'mic':'Mic','miqueas':'Mic',
    '1 sam':'1 Sam','2 sam':'2 Sam',
    '1 kings':'1 Kgs','2 kings':'2 Kgs','1 reyes':'1 Kgs','2 reyes':'2 Kgs',
    'wis':'Wis','sab':'Wis','sabiduria':'Wis',
    'sir':'Sir','eclesiastico':'Sir',
}
ROLES = (('first','Primera lectura'), ('psalm','Salmo o cántico'),
         ('second','Segunda lectura'), ('acclamation','Aclamación'),
         ('gospel','Evangelio'))

def unaccent(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                   if not unicodedata.combining(c)).strip()

def parse_citation(citation, translation="spanishdhh", *, psalm_numbering="hebrew"):
    if not citation: return [], 'Cita ausente'
    m = re.fullmatch(r'(.+?)\s+(\d{1,3})\s*[:,]\s*(\d[\d\s,.\-–]*)', citation.strip())
    if not m: return [], 'No indica versículos específicos; no se imprimirá un capítulo completo'
    book, chapter, verse_spec = m.groups()
    source_book = unaccent(book)
    book = BOOKS.get(source_book)
    if book is None: return [], 'Libro no reconocido; consulte la fuente'
    chapter = int(chapter)
    if book == 'Ps' and psalm_numbering != 'hebrew':
        return [], 'Numeración del salmo no verificada para la Biblia local'
    if not 1 <= chapter <= 150: return [], 'Capítulo inválido'
    ranges = []
    for part in re.split(r'\s*[,.;]\s*', verse_spec.strip()):
        if not part: continue
        if not re.fullmatch(r'\d{1,3}(?:\s*[-–]\s*\d{1,3})?', part):
            return [], 'Notación de versículos no compatible; consulte la fuente'
        a, _, b = part.replace('–','-').partition('-')
        lo, hi = int(a), int(b) if b else int(a)
        if lo < 1 or hi < lo or hi - lo > 80:
            return [], 'Intervalo de versículos no válido'
        ranges.append((lo,hi))
    if not ranges: return [], 'Referencia sin intervalos de versículos'
    note = None
    # Local DHH/RV use the English 2:10-13 numbering; the Mexican
    # lectionary prints Zac 2:14-17. Verified against DHH marginal numbering.
    if source_book in ('zac','zacarias') and chapter == 2 and ranges == [(14,17)]:
        if translation not in ('spanishdhh', 'spa-rv1909'):
            return [], 'Versificación de Zacarías no verificada para esta traducción'
        ranges = [(10,13)]
        note = 'Equivalencia de numeración: Zac 2,14-17 (litúrgica) = Zac 2,10-13 (Biblia local).'
    return [f'{book} {chapter}:{a}' + (f'-{b}' if b != a else '') for a,b in ranges], note

def select(day, form, data=None):
    if form not in ('auto', 'ordinary', 'proper'):
        raise ValueError('Forma de lecturas no válida')
    if data is None:
        data = liturgy.get(day)
    if data.get('date') and data['date'] != day.isoformat():
        raise ValueError('La fecha de los datos no coincide con la solicitada')
    if data.get('stale'):
        raise ValueError('Datos litúrgicos caducados: refrescar antes de mostrar lecturas')
    if data.get('coverage',{}).get('completeness') == 'calendar_only':
        raise ValueError('Solo hay calendario; no existen lecturas verificadas para este año')
    official = data.get('official_metadata') or {}
    proper = (official.get('verified_date') == day.isoformat()
              and official.get('readings_form') == 'proper'
              and isinstance(official.get('readings'),dict))
    if form == 'proper' and not proper:
        raise ValueError('No hay lecturas propias verificadas para esta fecha')
    if proper and form == 'auto':
        heading = unaccent(official.get('observance_heading') or '')
        title = unaccent((data.get('celebration',{}).get('title') or {}).get('es',''))
        stop = {'de','del','la','el','los','las','y','en','nuestro','senor','san','santa','santo','dia'}
        words = {w for w in re.findall(r'[a-z]{3,}',title) if w not in stop}
        overlap = sum(1 for w in words if w in heading)
        # Avoid selecting a local relic-only memorial over a general weekday.
        proper = len(words) >= 2 and overlap >= 2 and overlap * 2 >= len(words)
    if proper and form != 'ordinary':
        return data, official['readings'], 'Propias, Arquidiócesis de Guadalajara (confirmar aplicabilidad en Monterrey)'
    return data, data.get('readings') or {}, 'Feriales/generales, Ambo México (no leccionario diocesano oficial)'

def lookup(reference, translation, *, runner=subprocess.run):
    result = runner([CLIBLE,'verse',reference,'--json','--translation',translation],
                    capture_output=True,text=True,timeout=12,check=False)
    if result.returncode:
        raise ValueError('La Biblia local no pudo resolver este intervalo')
    try:
        parsed = json.loads(result.stdout)
        verses = parsed['verses']
        if not isinstance(verses,list) or not verses: raise ValueError()
        if any(not isinstance(x.get('text'),str) or not x['text'] for x in verses):
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError) as e:
        raise ValueError('Referencia sin versículos válidos en traducción instalada') from e
    m = re.fullmatch(r'.+?\s+(\d{1,3}):(\d{1,3})(?:-(\d{1,3}))?',reference)
    if not m: raise ValueError('Intervalo interno inválido')
    chapter,a,b=map(int,(m[1],m[2],m[3] or m[2]))
    found=[(int(x['chapter']),int(x['verse'])) for x in verses]
    if found != [(chapter,v) for v in range(a,b+1)]:
        raise ValueError('El motor bíblico devolvió versículos diferentes de los solicitados')
    return verses

def display(day=None, *, form='auto', translation='spanishdhh', out=None):
    out = out or sys.stdout
    if not re.fullmatch(r'[A-Za-z0-9_-]{2,40}',translation):
        raise ValueError('Identificador de traducción no válido')
    day = day or liturgy.today()
    data, citations, source = select(day, form)
    title = (data.get('celebration',{}).get('title') or {}).get('es','Celebración no identificada')
    print(f'LECTURAS DEL DÍA — {day.isoformat()} (America/Monterrey)',file=out)
    print(f'Celebración: {title}',file=out)
    print(f'Selección: {source}',file=out)
    print(f'Biblia instalada: {translation}',file=out)
    if data.get('reading_options'):
        print('Hay lecturas propias y feriales: --form proper / --form ordinary.',file=out)
    print('',file=out)
    missing=[]
    for key,label in ROLES:
        entry = citations.get(key)
        reference = entry.get('citation') if isinstance(entry,dict) else entry
        if not reference:
            if key == 'second':
                print('Segunda lectura: no indicada en el formulario seleccionado.',file=out)
            elif key in ('first', 'psalm', 'gospel'):
                missing.append(key)
                print(f'{label}: referencia no disponible en el formulario seleccionado.',file=out)
            continue
        print(f'{label}: {reference}',file=out)
        segments,note = parse_citation(reference, translation,
                                       psalm_numbering='unverified' if key == 'psalm' and source.startswith('Propias') else 'hebrew')
        if note:
            print(f'  Nota: {note}',file=out)
        if not segments:
            missing.append(key)
            print('  Texto no mostrado: referencia o versificación no verificable.',file=out)
            continue
        seen=set()
        for segment in segments:
            try:
                verses=lookup(segment,translation)
                for verse in verses:
                    tag=(verse['book_id'],verse['chapter'],verse['verse'])
                    if tag in seen: continue
                    seen.add(tag)
                    print(f"  {verse['book_id']} {verse['chapter']}:{verse['verse']}  {verse['text']}",file=out)
            except (OSError,ValueError,subprocess.TimeoutExpired) as e:
                missing.append(key)
                print(f'  No disponible en Biblia local ({segment}): {e}',file=out)
        print('',file=out)
    if missing:
        print('LECTURA PARCIAL: hay referencias sin texto local verificable.',file=out)
    return 2 if missing else 0
