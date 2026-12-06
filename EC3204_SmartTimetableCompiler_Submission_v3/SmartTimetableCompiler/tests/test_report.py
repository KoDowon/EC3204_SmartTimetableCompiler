import json
import tempfile
import unittest
from pathlib import Path

from backend.exporter import format_result, to_dict
from compiler.diagnostics import CompilerError
from test_cli import cli
from test_compiler import run, two


def course(sections):
    return 'COURSE A { CREDIT=(1,0,1); ' + ' '.join(
        f'SECTION S{i} {{ {meetings} }}' for i, meetings in enumerate(sections)) + ' } '


MEETING = 'MEETING { DAY=MON; TIME=09:00-10:00; BUILDING="C2"; ROOM="101"; } '


class ReportRegressions(unittest.TestCase):
    def test_exact_bound_and_unreachable_bound(self):
        src = two().replace('TAKE A.A01; TAKE B.A01;', 'OPTIONAL A; OPTIONAL B;')
        src = src.replace('CHECK;', 'CONSTRAINTS { MAXIMIZE total_credits(); } GENERATE;')
        for optimized in (True, False):
            best = run(src, opt=optimized)
            self.assertEqual((best.evaluated, best.search_stop, best.execution.objective.value),
                             (1, 'objective_bound', 6))
            conflict = run(src.replace('10:30 - 12:00', '10:00 - 12:00'), opt=optimized)
            self.assertEqual((conflict.search_stop, conflict.execution.objective.value),
                             ('exhausted', 3))

    def test_conflict_sample_and_omission_boundary(self):
        for count, expected in [(6, 15), (7, 21), (100, 21)]:
            for select, mode, status in [('TAKE A.S0;', 'CHECK', 'REJECT'),
                                         ('CHOOSE A;', 'GENERATE', 'UNSAT')]:
                result = run(course([MEETING * count]) + select + mode + ';')
                reasons = to_dict(result)['violations']
                self.assertEqual(result.status, status)
                self.assertEqual(len(reasons), expected)
                self.assertEqual('omitted' in reasons[-1], count >= 7)
        rooms = run(course([MEETING] * 100) + 'CONSTRAINTS { REQUIRE catalog_rooms_ok(); } CHECK;')
        self.assertEqual(sum('RoomConflict' in x for x in rooms.execution.violations), 20)
        self.assertIn('omitted', rooms.execution.violations[-1])

    def test_partial_evaluation_and_reason_scope(self):
        src = course([MEETING]) + 'OPTIONAL A; CONSTRAINTS { MAXIMIZE 1/class_count(MON); } GENERATE;'
        for optimized in [True, False]:
            result = run(src, opt=optimized)
            data = to_dict(result)
            self.assertEqual((data['result'], data['evaluation_errors'], data['search_stop']),
                             ('ACCEPT', 1, 'exhausted'))
            self.assertIn('error[RUN001]', data['sample_evaluation_error'])
            self.assertIn('Sample candidate error:', format_result(result))
        src = course([MEETING]) + 'TAKE A.S0; CONSTRAINTS { REQUIRE FALSE; REQUIRE free_day(MON); } GENERATE;'
        result = run(src)
        self.assertEqual((result.status, to_dict(result)['reason_scope']), ('UNSAT', 'representative'))
        self.assertIn('Representative rejection:', format_result(result))

    def test_catalog_labels(self):
        for label in [' C2', 'C2 ', 'C\u200b2', 'C2\ufeff']:
            invalid = [
                (course([MEETING.replace('"C2"', f'"{label}"')]), 'SEM018'),
                (course([MEETING.replace('"101"', f'"{label}"')]), 'SEM018'),
                (course([MEETING]).replace('CREDIT=', f'CODE="{label}"; CREDIT='), 'SEM018'),
                (f'TRAVEL ("Y","{label}")=1min;', 'SEM020'),
                (f'TRAVEL ("{label}","Y")=1min;', 'SEM020'),
            ]
            for text, code in invalid:
                with self.subTest(label=label, code=code), self.assertRaises(CompilerError) as err:
                    run(text+'CHECK;')
                self.assertEqual(err.exception.code, code)
        valid = two(building='a', travel='TRAVEL ("a","A")=0min;',
                    extra='CONSTRAINTS { REQUIRE travel_ok(); }')
        self.assertEqual(run(valid).status, 'ACCEPT')

    def test_text_strings_are_distinguishable(self):
        for spelling, decoded in [(r'X\nY', 'X\nY'), (r'X\\nY', r'X\nY')]:
            src = course([MEETING.replace('C2', spelling)]) + 'TAKE A.S0; CHECK;'
            result = run(src)
            self.assertTrue(format_result(result).splitlines()[-1].endswith(spelling))
            self.assertEqual(json.loads(format_result(result, 'json'))['meetings'][0]['building'], decoded)

    def test_cli_option_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'input.src'
            path.write_text('CHECK;', encoding='utf-8')
            for phase, flag in [('lex', ['--format', 'json']), ('sema', ['--no-opt'])]:
                result = cli('--phase', phase, *flag, path)
                self.assertEqual((result.returncode, result.stdout), (2, ''))
                self.assertIn('requires', result.stderr)
            self.assertEqual(cli('--phase', 'ir', '--no-opt', path).returncode, 0)
            self.assertEqual(cli('--run', '--no-opt', '--format', 'json', path).returncode, 0)
