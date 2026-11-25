import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

WRAPPER = Path(__file__).resolve().parents[1] / 'scripts' / 'bible'


class BibleWrapperTest(unittest.TestCase):
    def test_routes_and_translation_selection(self):
        with tempfile.TemporaryDirectory() as home:
            bindir = Path(home) / '.local' / 'bin'
            bindir.mkdir(parents=True)
            for name in ('clible', 'melquisedec'):
                script = bindir / name
                script.write_text('#!/usr/bin/python3\nimport json,sys\nprint(json.dumps([' + repr(name) + ', *sys.argv[1:]]))\n')
                script.chmod(0o700)
            env = dict(os.environ, HOME=home, CLIBLE_DATA_DIR=str(Path(home)/'data'))
            cases = [
                (['verse','John 3:16'], ['clible','verse','--translation','spanishdhh','John 3:16']),
                (['search','hijo del hombre'], ['clible','search','--translation','spanishdhh','hijo del hombre']),
                (['search','amor','-t','dhh'], ['clible','search','amor','-t','spanishdhh']),
                (['verse','John 1:1','--translation=DHH'], ['clible','verse','John 1:1','--translation=spanishdhh']),
                (['verse','John 1:1','-tdhh'], ['clible','verse','John 1:1','-tspanishdhh']),
                (['verse','Tobit 1:1','-t','spablm'], ['clible','verse','Tobit 1:1','-t','spablm']),
                (['verse','John 1:1','--all'], ['clible','verse','John 1:1','--all']),
                (['verse','John 1:1','--language','es'], ['clible','verse','John 1:1','--language','es']),
                (['search','--','-tdhh'], ['clible','search','--translation','spanishdhh','--','-tdhh']),
                (['seed','list'], ['clible','seed','list']),
                (['analytics','book','John'], ['clible','analytics','book','--translation','spanishdhh','John']),
                (['today'], ['melquisedec','readings']),
                (['today','--date','2026-12-25','--form','proper','-t','dhh'], ['melquisedec','readings','--date','2026-12-25','--form','proper','-t','spanishdhh']),
                (['today','--help'], ['melquisedec','readings','--help']),
                (['--today'], ['melquisedec','readings']),
                (['--today','--translation','dhh'], ['melquisedec','readings','--translation','spanishdhh']),
            ]
            for args, expected in cases:
                with self.subTest(args=args):
                    r = subprocess.run([str(WRAPPER),*args],env=env,capture_output=True,text=True,check=True)
                    self.assertEqual(json.loads(r.stdout), expected)
