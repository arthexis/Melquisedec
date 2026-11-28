import io
import json
import subprocess
import unittest
from datetime import date
from unittest.mock import patch
from melquisedec import daily_text

class CitationTests(unittest.TestCase):
    def test_zechariah_lectionary_numbering(self):
        refs, note = daily_text.parse_citation('Zacarías 2, 14-17')
        self.assertEqual(refs, ['Zech 2:10-13'])
        self.assertIn('litúrgica', note)
    def test_discontinuous_verses_and_psalm(self):
        self.assertEqual(daily_text.parse_citation('1 Cor 15:20-26, 28')[0],
                         ['1 Cor 15:20-26', '1 Cor 15:28'])
        self.assertEqual(daily_text.parse_citation('Ps 119:14, 24, 72, 103, 111, 131')[0],
                         ['Ps 119:14','Ps 119:24','Ps 119:72','Ps 119:103','Ps 119:111','Ps 119:131'])
    def test_local_dhh_psalm_versification(self):
        self.assertEqual(daily_text.parse_citation('Ps 84:3-4')[0], ['Ps 84:2-3'])
        self.assertEqual(daily_text.parse_citation('Ps 51:3-5')[0], ['Ps 51:1-3'])
        self.assertEqual(daily_text.parse_citation('Ps 95:1-2')[0], ['Ps 95:1-2'])
        self.assertFalse(daily_text.parse_citation('Ps 51:1')[0])
        self.assertFalse(daily_text.parse_citation('Ps 95:12')[0])
        self.assertEqual(daily_text.parse_citation('Ps 84:3-4', 'spablm')[0], ['Ps 84:3-4'])

    def test_underspecified_canticle_is_never_whole_chapter(self):
        refs, reason = daily_text.parse_citation('Lc 1')
        self.assertFalse(refs)
        self.assertIn('versículos', reason)
    def test_unverified_translation_and_psalm_numbering_fail_closed(self):
        self.assertFalse(daily_text.parse_citation('Zacarías 2,14-17', 'web')[0])
        self.assertFalse(daily_text.parse_citation('Sal 143,1-2', psalm_numbering='unverified')[0])
        self.assertEqual(daily_text.parse_citation('Ps 144:1-2')[0], ['Ps 144:1-2'])
        self.assertFalse(daily_text.parse_citation('LibroDesconocido 1:1')[0])
        self.assertFalse(daily_text.parse_citation('Ps 23:1a')[0])

    def test_missing_required_reference_is_partial(self):
        data = {'date':'2026-11-22', 'readings':{'first':{'citation':'Rev 1:1'}}, 'stale':False}
        with patch.object(daily_text.liturgy, 'get', return_value=data), patch.object(daily_text, 'lookup', return_value=[{'book_id':'REV','chapter':1,'verse':1,'text':'fixture'}]):
            output = io.StringIO()
            self.assertEqual(daily_text.display(date(2026,11,22), form='ordinary', out=output), 2)
            self.assertIn('referencia no disponible', output.getvalue())

    def test_recognized_books_and_aliases(self):
        self.assertEqual(len(daily_text.BOOK_IDS), 85)
        for ref, expected in [('Mark 1:1','Mark 1:1'), ('Marcos 1,1','Mark 1:1'),
                              ('Eph 2:8','Eph 2:8'), ('Santiago 1,1','Jas 1:1'),
                              ('1Thess 1:1','1 Thess 1:1'), ('1 Juan 1,1','1 John 1:1')]:
            self.assertEqual(daily_text.parse_citation(ref)[0], [expected])

    def test_deuterocanonical_citations_use_explicit_book_ids(self):
        for ref, expected in [('Tobías 1,1','TOB 1:1'), ('Sabiduría 2,1-2','WIS 2:1-2'),
                              ('Sirácide 3,1','SIR 3:1'), ('2 Macabeos 7,1','2MA 7:1'),
                              ('Daniel griego 13,1','DAG 13:1'), ('Daniel 13,1','Dan 13:1')]:
            self.assertEqual(daily_text.parse_citation(ref)[0], [expected])
        self.assertFalse(daily_text.parse_citation('Macabeos 1,1')[0])

    def test_deuterocanonical_lookup_never_substitutes_translation(self):
        def missing(args, **kwargs):
            self.assertEqual(args, [daily_text.CLIBLE,'verse','TOB 1:1','--json','--translation','spanishdhh'])
            return subprocess.CompletedProcess(args,1,'','')
        with self.assertRaises(ValueError):
            daily_text.lookup('TOB 1:1','spanishdhh',runner=missing)
        def present(args, **kwargs):
            self.assertEqual(args[-1], 'spablm')
            return subprocess.CompletedProcess(args,0,json.dumps({'verses':[{'book_id':'TOB','chapter':1,'verse':1,'text':'fixture'}]}),'')
        self.assertEqual(daily_text.lookup('TOB 1:1','spablm',runner=present)[0]['book_id'],'TOB')

    def test_wrong_date_and_invalid_form_rejected(self):
        with self.assertRaisesRegex(ValueError, 'fecha'):
            daily_text.select(date(2026,11,22), 'ordinary', {'date':'2026-11-21'})
        with self.assertRaisesRegex(ValueError, 'Forma'):
            daily_text.select(date(2026,11,22), 'invalid', {})

    def test_proper_requires_exact_date(self):
        fake={'readings':{'gospel':{'citation':'Luke 20:27-40'}},
              'official_metadata':{'verified_date':'2026-11-21','readings_form':'proper','observance_heading':'Memoria Presentación de la Santísima Virgen María','readings':{'gospel':'Mateo 12,46-50'}},'celebration':{'title':{'es':'Presentación de la Santísima Virgen María'}}}
        _, references, _=daily_text.select(date(2026,11,21),'auto',fake)
        self.assertEqual(references['gospel'],'Mateo 12,46-50')
        _, references, _=daily_text.select(date(2026,11,22),'auto',fake)
        self.assertEqual(references['gospel']['citation'],'Luke 20:27-40')
    def test_calendar_only_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Solo hay calendario'):
            daily_text.select(date(2028,12,12),'auto', {'coverage':{'completeness':'calendar_only'}})
    def test_local_proper_does_not_override_unrelated_weekday(self):
        obj={'celebration':{'title':{'es':'Viernes de la 33 semana del Tiempo Ordinario'}},
             'readings':{'first':{'citation':'Rev 10:8-11'}},
             'official_metadata':{'verified_date':'2026-11-20',
                'readings_form':'proper','observance_heading':'Beatos Anacleto González y Compañeros',
                'readings':{'first':'2 Corintios 6, 4-10'}}}
        _,refs,source=daily_text.select(date(2026,11,20),'auto',obj)
        self.assertEqual(refs['first']['citation'],'Rev 10:8-11')
        self.assertIn('Ambo',source)
        _,refs,_=daily_text.select(date(2026,11,20),'proper',obj)
        self.assertEqual(refs['first'],'2 Corintios 6, 4-10')

    def test_clible_output_verified(self):
        sample={'type':'verse_lookup','verses':[{'book_id':'LUK','chapter':1,'verse':46,'text':'Texto de prueba'},
                                                 {'book_id':'LUK','chapter':1,'verse':47,'text':'Otro texto'}]}
        def fake(args,**kwargs):
            self.assertEqual(args[:3], [daily_text.CLIBLE, 'verse','Luke 1:46-47'])
            return subprocess.CompletedProcess(args,0,json.dumps(sample),'')
        self.assertEqual(len(daily_text.lookup('Luke 1:46-47','spanishdhh',runner=fake)),2)
        sample['verses'][0]['book_id']='MAT'
        with self.assertRaisesRegex(ValueError,'libro'):
            daily_text.lookup('Luke 1:46-47','spanishdhh',runner=fake)
        sample['verses'][0]['book_id']='LUK'
        sample['verses'][1]['verse']=48
        with self.assertRaisesRegex(ValueError,'diferentes'):
            daily_text.lookup('Luke 1:46-47','spanishdhh',runner=fake)
    def test_display_no_official_text_persisted(self):
        source={'date':'2026-11-21','celebration':{'title':{'es':'Presentación de la Santísima Virgen María'}},
                'readings':{'first':{'citation':'Rev 11:4-12'}},'stale':False,
                'official_metadata':{'verified_date':'2026-11-21','readings_form':'proper','observance_heading':'Memoria Presentación de la Santísima Virgen María',
                                     'readings':{'first':'Zacarías 2,14-17','gospel':'Mateo 12,46-50','psalm':'Lc 1'}}}
        output=io.StringIO()
        fake_verse=lambda r,t:[{'book_id':'ZEC','chapter':2,'verse':10,'text':'Prueba'}] if r=='Zech 2:10-13' else [{'book_id':'MAT','chapter':12,'verse':46,'text':'Prueba'}]
        with patch.object(daily_text.liturgy,'get',return_value=source),patch.object(daily_text,'lookup',side_effect=fake_verse):
            code=daily_text.display(date(2026,11,21),out=output)
        self.assertEqual(code,2)  # Lc 1 cannot be expanded without exact verses
        self.assertIn('Propias',output.getvalue())
        self.assertIn('equivalencia',output.getvalue().lower())
