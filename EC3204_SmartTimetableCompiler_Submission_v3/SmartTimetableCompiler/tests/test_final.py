import itertools
import json
import random
import tempfile
import unittest
from pathlib import Path

from backend.schedule import overlapping_pairs
from compiler.ir import MeetingIR
from test_cli import cli


class FinalRegressionTests(unittest.TestCase):
    def test_bom_unicode_paths_and_phase_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / '현장 입력.src'
            p.write_bytes(('LET name = "📚";\r\nCHECK;').encode('utf-8-sig'))
            for phase in ('lex', 'parse', 'sema', 'ir'):
                with self.subTest(phase=phase):
                    result = cli('--phase', phase, p.name, cwd=folder)
                    self.assertEqual((result.returncode, result.stderr), (0, ''))
                    if phase == 'lex':
                        rows = result.stdout.splitlines()
                        self.assertEqual(rows[0].split(), ['LET', '"LET"', '1', '1'])
                        self.assertIn('"CHECK"\t2\t1', result.stdout)
            p.write_bytes(b'\xef\xbb\xbf \n//no program')
            result = cli('--phase', 'lex', p)
            self.assertEqual(result.returncode, 2)
            self.assertIn('error[IN002]', result.stderr)

    def test_score_only_feasible_candidates(self):
        obj = 'MINIMIZE 1 / class_count(MON);'
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'objective.src'
            for constraint, order, optimized in itertools.product(
                    ['TRUE', 'FALSE'], [0, 1], [True, False]):
                clauses = [f'CONSTRAINTS {{ REQUIRE {constraint}; }}',
                           'CONSTRAINTS { ' + obj + ' }']
                if order:
                    clauses.reverse()
                p.write_text('\n'.join(clauses + ['GENERATE;']), encoding='utf-8')
                args = [] if optimized else ['--no-opt']
                with self.subTest(constraint=constraint, order=order, optimized=optimized):
                    result = cli('--run', '--format', 'json', *args, p)
                    if constraint == 'TRUE':
                        self.assertEqual(result.returncode, 2)
                        self.assertIn('error[RUN001]', result.stderr)
                    else:
                        self.assertEqual((result.returncode, result.stderr), (0, ''))
                        data = json.loads(result.stdout)
                        self.assertEqual((data['result'], data['evaluation_errors']), ('UNSAT', 0))
                        self.assertIn('ConstraintViolation', data['violations'][0])

    def test_overlap_scan_matches_exhaustive_oracle(self):
        rng = random.Random(3204)
        for _ in range(100):
            meetings = []
            for sid in range(rng.randrange(1, 24)):
                start = rng.randrange(0, 48)
                meetings.append(MeetingIR(sid, 0, start, start + rng.randrange(1, 16),
                                          'C2', {}, None))
            meetings.sort(key=lambda m: (m.start, m.end, m.section_id))
            expected = [(a, b) for a, b in itertools.combinations(meetings, 2)
                        if max(a.start, b.start) < min(a.end, b.end)]
            self.assertEqual(list(overlapping_pairs(meetings)), expected)

