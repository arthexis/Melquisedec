"""Local, read-only, provenance-gated JSONL corpus export."""
import argparse,json,sqlite3,sys,time
from pathlib import Path
from contextlib import closing
from .edition_rights import verified_editions,SBLM_DIGEST,SBLM_SOURCE
from .read_api import translation_id

SCHEMA=1

def stream(conn,edition,*,book=None,offset=0,limit=1000):
    edition=translation_id(edition)
    if not 0<=offset<=1000000 or not 1<=limit<=100000:raise ValueError('invalid_range')
    if edition not in verified_editions(conn):raise ValueError('edition_not_verified_for_corpus')
    sql='SELECT v.book_id,v.chapter,v.verse,v.text FROM verses v JOIN books b ON b.id=v.book_id WHERE v.translation_id=?';params=[edition]
    if book is not None:
        if not conn.execute('SELECT 1 FROM books WHERE id=?',(book,)).fetchone():raise ValueError('book_unavailable')
        sql+=' AND v.book_id=?';params.append(book)
    sql+=' ORDER BY b.position,v.chapter,v.verse LIMIT ? OFFSET ?';params.extend((limit,offset))
    for index,(b,ch,v,t) in enumerate(conn.execute(sql,params),offset):
        yield dict(schema=SCHEMA,stream_index=index,edition=edition,book_id=b,chapter=ch,verse=v,text=t,source=SBLM_SOURCE,edition_digest=SBLM_DIGEST,versification='source-native')

def main(argv=None):
    p=argparse.ArgumentParser(prog='melquisedec bible stream');p.add_argument('-t','--translation',required=True);p.add_argument('--book');p.add_argument('--offset',type=int,default=0);p.add_argument('--limit',type=int,default=100000);p.add_argument('--format',choices=('jsonl',),default='jsonl');a=p.parse_args(argv)
    try:
        path=Path.home()/'.local/share/clible/clible.db'
        with closing(sqlite3.connect(path.resolve(strict=True).as_uri()+'?mode=ro',uri=True,timeout=2)) as c:
            c.execute('PRAGMA query_only=ON');c.execute('BEGIN');deadline=[time.monotonic()+10];c.set_progress_handler(lambda:int(time.monotonic()>deadline[0]),1000)
            for row in stream(c,a.translation,book=a.book,offset=a.offset,limit=a.limit):
                print(json.dumps(row,ensure_ascii=False,separators=(',',':')))
                # Consumer backpressure is not SQLite execution time.
                deadline[0]=time.monotonic()+10
        return 0
    except (OSError,ValueError,sqlite3.Error) as e:
        print(str(e),file=sys.stderr);return 1
