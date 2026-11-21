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
    def test_underspecified_canticle_is_never_whole_chapter(self):
        refs, reason = daily_text.parse_citation('Lc 1')
        self.assertFalse(refs)
        self.assertIn('versículos', reason)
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
