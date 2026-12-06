import unittest
import subprocess
import tempfile
import json
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
INVALID=ROOT/'examples/invalid'
VALID=ROOT/'examples/valid'
ERRORS={
'empty':'IN002','garbage':'LEX001','invalid_character':'LEX001','unclosed_string':'LEX002','unclosed_comment':'LEX003',
'malformed_time':'LEX004','huge_literal':'LEX005','missing_semicolon':'SYN001','missing_brace':'SYN002','bad_statement':'SYN002','too_deep':'SYN003',
'bad_course':'SEM001','bad_section':'SEM002','bad_argument_type':'SEM003','bad_require_type':'SEM004','duplicate_course':'SEM005','invalid_time':'SEM006','invalid_range':'SEM007','bad_operator':'SEM008','unknown_name':'SEM009','missing_field':'SEM010','duplicate_field':'SEM011','unknown_function':'SEM012','wrong_arity':'SEM013','double_take':'SEM014','dynamic_let':'SEM015','divide_zero':'SEM016','bad_field_type':'SEM017','bad_field_value':'SEM018','bad_mode':'SEM019','duplicate_travel':'SEM020','bad_objective':'SEM021'}

def cli(*args, cwd=ROOT):
    launcher = [sys.executable, str(ROOT/'main.py')] if os.name == 'nt' else [str(ROOT/'run.sh')]
    return subprocess.run([*launcher, *map(str,args)], cwd=cwd, capture_output=True,
                          encoding='utf-8', timeout=10)

class CLITests(unittest.TestCase):
    def test_all_phases(self):
        for path in [ROOT/'examples/base.src',*sorted(VALID.glob('*.src'))]:
            for phase in ['lex','parse','sema','ir']:
                with self.subTest(file=path.name,phase=phase):
                    r=cli('--phase',phase,path); self.assertEqual(r.returncode,0,r.stderr); self.assertTrue(r.stdout.strip()); self.assertEqual(r.stderr,'')
    def test_all_error_codes(self):
        for name,code in ERRORS.items():
            with self.subTest(name=name):
                r=cli('--phase','ir',INVALID/(name+'.src')); self.assertEqual(r.returncode,2,r.stderr); self.assertEqual(r.stdout,''); self.assertIn(f'error[{code}]',r.stderr); self.assertEqual(len(r.stderr.splitlines()),1)
    def test_demo_three(self):
        for name,code in [('bad_section','SEM002'),('bad_argument_type','SEM003'),('bad_require_type','SEM004')]:
            p=INVALID/(name+'.src')
            self.assertEqual(cli('--phase','lex',p).returncode,0); self.assertEqual(cli('--phase','parse',p).returncode,0)
            r=cli('--phase','sema',p); self.assertEqual(r.returncode,2); self.assertIn(code,r.stderr)
    def test_runtime_error(self):
        p=INVALID/'runtime_divide_zero.src'; self.assertEqual(cli('--phase','ir',p).returncode,0)
        r=cli('--run',p); self.assertEqual(r.returncode,2); self.assertIn('RUN001',r.stderr)
    def test_arbitrary_path_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'other name.txt'; p.write_text('CHECK;',encoding='utf-8')
            self.assertEqual(cli('--phase','ir',p.name,cwd=d).returncode,0)
            for src in [b'',b' \t\n',b'/* hello */',b'\xff']:
                p.write_bytes(src)
                for phase in ['lex','parse','sema','ir']:
                    r=cli('--phase',phase,p); self.assertEqual(r.returncode,2,r.stderr)
            p.unlink(); r=cli('--phase','ir',p); self.assertIn('IN001',r.stderr); self.assertEqual(r.returncode,2)
    def test_json(self):
        r=cli('--run',VALID/'generate.src','--format','json'); self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(json.loads(r.stdout)['objective']['value'],110)
    def test_reject_is_successful_execution(self):
        r=cli('--run',VALID/'travel_reject.src'); self.assertEqual(r.returncode,0); self.assertIn('Result: REJECT',r.stdout)
    def test_no_opt(self):
        r=cli('--phase','ir',ROOT/'examples/base.src','--no-opt'); self.assertIn('MUL',r.stdout); self.assertIn('ADD',r.stdout)
