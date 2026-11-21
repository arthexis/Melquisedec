import os
import subprocess
import tempfile
import unittest
from pathlib import Path

WRAPPER = Path(__file__).resolve().parents[1] / 'scripts' / 'bible'

class BibleWrapperTest(unittest.TestCase):
    def test_today_and_legacy_routes(self):
        with tempfile.TemporaryDirectory() as home:
            bindir = Path(home) / '.local' / 'bin'
            bindir.mkdir(parents=True)
            for name in ('clible', 'melquisedec'):
                script = bindir / name
                script.write_text('#!/bin/sh\necho ' + name + ' "$@"\n', encoding='utf-8')
                script.chmod(0o700)
            env = dict(os.environ, HOME=home)
            legacy = subprocess.run(['sh', str(WRAPPER),'verse','John 3:16'],
                                    env=env, capture_output=True, text=True,check=True)
            self.assertEqual(legacy.stdout.strip(),'clible verse John 3:16')
            today = subprocess.run(['sh', str(WRAPPER),'--today','--translation','spanishdhh'],
                                   env=env,capture_output=True,text=True,check=True)
            self.assertEqual(today.stdout.strip(),'melquisedec readings --translation spanishdhh')
