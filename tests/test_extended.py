import copy
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from melquisedec import official, extended, liturgy

HTML = """<html><body>
<div>21 de Noviembre de 2026</div>
<div>Lecturas de Noviembre</div><h1>21 de noviembre del 2026</h1>
<h2>Memoria, PRESENTACIÓN / Lecturas propias.</h2>
<h3>ANTÍFONA DE ENTRADA</h3><p>Texto no reproducido.</p>
<h3>ORACIÓN COLECTA</h3><p>Texto no reproducido.</p>
<h3>PRIMERA LECTURA</h3><p>Del libro del profeta Zacarías 2, 14-17 (texto omitido)</p>
<h3>SALMO RESPONSORIAL Lc 1</h3>
<h3>ACLAMACIÓN ANTES DEL EVANGELIO Lc 11, 28</h3>
<h3>EVANGELIO</h3><p>Del santo Evangelio según san Mateo 12, 46-50 (texto omitido)</p>
</body></html>"""

class OfficialTest(unittest.TestCase):
    def test_proper_metadata_without_text(self):
        day = date(2026, 11, 21)
        got = official.parse(HTML, day, official.SOURCE.format(21))
        self.assertEqual(got['verified_date'], day.isoformat())
        self.assertEqual(got['readings_form'], 'proper')
        self.assertEqual(got['readings']['first'], 'Zacarías 2, 14-17')
        self.assertEqual(got['readings']['gospel'], 'Mateo 12, 46-50')
        self.assertTrue(got['missal_sections_available']['collect'])
        self.assertFalse(got['text_reuse_permitted'])
        self.assertNotIn('Texto no reproducido', str(got))

    def test_heading_never_caches_prose(self):
        html = HTML.replace('SALMO RESPONSORIAL Lc 1', 'SALMO RESPONSORIAL Lc 1 texto protegido')
        got = official.parse(html, date(2026,11,21), official.SOURCE.format(21))
        self.assertIsNone(got['readings']['psalm'])
        self.assertNotIn('texto protegido', str(got))

    def test_unsupported_citation_not_truncated(self):
        for ref in ('Mateo 12, 46-50a', 'Mateo 12, 46-50; 13, 1', 'Mateo 12, 46-50, 52'):
            self.assertIsNone(official.citation(ref))
        self.assertEqual(official.citation('Mateo 12, 46-50 (texto omitido)'), 'Mateo 12, 46-50')

    def test_maccabees_requires_explicit_book_number(self):
        self.assertEqual(official.citation('Del segundo libro de los Macabeos 7, 1-2'), '2 Macabeos 7, 1-2')
        self.assertEqual(official.citation('1 Macabeos 1, 1'), '1 Macabeos 1, 1')
        self.assertIsNone(official.citation('Macabeos 1, 1'))
        self.assertIsNone(official.citation('Del segundo libro de 1 Macabeos 1, 1'))

    def test_numbered_books_never_become_unnumbered_books(self):
        from melquisedec.daily_text import parse_citation
        for raw, expected, segment in (
            ('1 Juan 3, 1-2', '1 Juan 3, 1-2', '1 John 3:1-2'),
            ('De la tercera carta de san Juan 1, 5-8', '3 Juan 1, 5-8', '3 John 1:5-8'),
            ('2 Corintios 1, 3-4', '2 Corintios 1, 3-4', '2 Cor 1:3-4'),
            ('Del santo Evangelio según san Juan 3, 1-2', 'Juan 3, 1-2', 'John 3:1-2'),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(official.citation(raw), expected)
                self.assertEqual(parse_citation(expected)[0], [segment])
        for raw in ('De la carta de san Juan 1, 1',
                    '4 Juan 1, 1', '0 Juan 1, 1',
                    'De la segunda carta de 1 Juan 1, 1',
                    'Corintios 1, 1', '2 Mateo 1, 1'):
            with self.subTest(raw=raw):
                self.assertIsNone(official.citation(raw))

    def test_wrong_date_rejected(self):
        with self.assertRaises(ValueError):
            official.parse(HTML, date(2027,11,21), official.SOURCE.format(21))

    def test_month_changed_never_fetches_reused_url(self):
        with patch.object(official, 'fetch', side_effect=AssertionError('fetched')) as mock:
            result = official.observe(date(2026,10,21), local_day=date(2026,11,20))
        self.assertIsNone(result)
        mock.assert_not_called()

    def test_different_forms_never_replace_ambo_citations(self):
        d = date(2026,11,21)
        original = {'readings': {'first': {'citation': 'Rev 11:4-12'}, 'gospel': {'citation': 'Luke 20:27-40'}},
                    'sources': [], 'warnings': []}
        meta = official.parse(HTML, d, official.SOURCE.format(21))
        with patch.object(official, 'observe', return_value=meta):
            r = liturgy.add_official_metadata(copy.deepcopy(original), d)
        self.assertEqual(r['readings']['gospel']['citation'], 'Luke 20:27-40')
        self.assertEqual(r['reading_options']['guadalajara_proper']['gospel'], 'Mateo 12, 46-50')
        self.assertEqual(r['coverage']['completeness'], 'partial')
        self.assertFalse(r['text_rights']['copied_content'])

class CalendarOnlyTest(unittest.TestCase):
    def test_2028_calendar_no_invented_lectionary(self):
        d = date(2028,12,12)
        now = datetime(2026,11,20,tzinfo=timezone.utc)
        fake = lambda day: {'calendar':'mexico','date':day.isoformat(),
                            'primary':{'name':'Nuestra Señora de Guadalupe','rank':'SOLEMNITY',
                                       'color':'WHITE','season':'ADVENT','week':2},
                            'alternatives':[]}
        with tempfile.TemporaryDirectory() as folder:
            got = extended.get(d,directory=folder,now=now,engine=fake)
            self.assertEqual(got['coverage']['completeness'], 'calendar_only')
            self.assertTrue(all(v is None for v in got['readings'].values()))
            self.assertEqual(extended.get(d,directory=folder,now=now,engine=lambda _: 1),got)
            stale = extended.get(d,directory=folder,now=now+timedelta(days=2),
                                 engine=lambda _: (_ for _ in ()).throw(RuntimeError('offline')))
            self.assertTrue(stale['stale'])
            self.assertEqual(stale['coverage']['completeness'], 'calendar_only')
