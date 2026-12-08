import sqlite3,unittest
from unittest.mock import patch
from melquisedec.bible_stream import stream
class StreamTests(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:');self.c.executescript('CREATE TABLE books(id TEXT,position INT);CREATE TABLE verses(book_id TEXT,chapter INT,verse INT,text TEXT,translation_id TEXT);');self.c.executemany('INSERT INTO books VALUES(?,?)',[('GEN',1),('EXO',2)]);self.c.executemany('INSERT INTO verses VALUES(?,?,?,?,?)',[('EXO',1,1,'b','spablm'),('GEN',1,2,'á','spablm'),('GEN',1,1,'a','spablm')])
 def tearDown(self):self.c.close()
 @patch('melquisedec.bible_stream.verified_editions',return_value=('spablm',))
 def test_order_filter_resume(self,m):
  rows=list(stream(self.c,'spablm'));self.assertEqual([r['text'] for r in rows],['a','á','b']);self.assertEqual(list(stream(self.c,'spablm',offset=1,limit=1)),rows[1:2]);self.assertEqual(list(stream(self.c,'spablm',book='GEN')),rows[:2]);self.assertEqual(rows[0]['versification'],'source-native')
 @patch('melquisedec.bible_stream.verified_editions',return_value=())
 def test_deny_before_output(self,m):
  with self.assertRaisesRegex(ValueError,'edition_not_verified'):next(stream(self.c,'spablm'))
 @patch('melquisedec.bible_stream.verified_editions',return_value=('spablm',))
 def test_bad(self,m):
  for kw in ({'offset':-1},{'limit':0},{'book':'ZZZ'}):
   with self.assertRaises(ValueError):list(stream(self.c,'spablm',**kw))
