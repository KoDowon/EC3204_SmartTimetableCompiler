import itertools
import json
import random
import tempfile
import unittest
from pathlib import Path

from compiler.diagnostics import CompilerError
from test_cli import cli
from test_compiler import run, two


class ReviewRegressionTests(unittest.TestCase):
    def test_strings_stay_on_one_output_line(self):
        source = two(building='C2\\nrow').replace('CHECK;', 'LET note = "실습\\nA\\tB"; CHECK;')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'display.src'
            path.write_text(source, encoding='utf-8')
            sema = cli('--phase', 'sema', path)
            self.assertEqual(sema.returncode, 0, sema.stderr)
            self.assertIn(r'constant note: String = 실습\nA\tB', sema.stdout.splitlines())
            txt = cli('--run', path)
            self.assertEqual(txt.returncode, 0, txt.stderr)
            self.assertIn(r'C2\nrow', txt.stdout)
            self.assertNotIn('row', txt.stdout.splitlines())
            data = json.loads(cli('--run', '--format', 'json', path).stdout)
            self.assertEqual(data['meetings'][1]['building'], 'C2\nrow')
            path.write_text('LET x = "a\u2028b"; CHECK;', encoding='utf-8')
            lexer = cli('--phase', 'lex', path)
            self.assertEqual(lexer.returncode, 0, lexer.stderr)
            string_row = next(row for row in lexer.stdout.splitlines() if row.startswith('STRING'))
            encoded = string_row.split('\t')[0].split(maxsplit=1)[1]
            self.assertEqual(json.loads(encoded), '"a\u2028b"')
            for phase in ['parse', 'sema', 'ir']:
                result = cli('--phase', phase, path)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn('\u2028', result.stdout)

    def test_generator_matches_exhaustive_fixed_schedules(self):
        rng = random.Random(3204)
        for trial in range(24):
            courses = ['A', 'B', 'C']
            blocks = []
            for course in courses:
                sections = []
                for section in ['S0', 'S1']:
                    start = rng.randrange(4)
                    day = rng.choice(['MON', 'TUE'])
                    sections.append(f'SECTION {section} {{ MEETING {{ DAY={day}; '
                                    f'TIME=1{start}:00-1{start+1}:00; BUILDING="X"; }} }}')
                blocks.append(f'COURSE {course} {{ CREDIT=(1,0,1); ' + ' '.join(sections) + ' }')
            catalog = '\n'.join(blocks)
            required = 'REQUIRE class_count(MON) >= 1;'
            expected = []
            for ids in itertools.product([0, 1], [2, 3], [4, 5, None]):
                takes = [f'TAKE {course}.S{sid % 2};' for course, sid in zip(courses, ids)
                         if sid is not None]
                fixed = run(catalog + ' '.join(takes) + 'CONSTRAINTS { ' + required + ' } CHECK;')
                if fixed.status == 'ACCEPT':
                    gap = sum(b.start-a.end for meetings in fixed.schedule.by_day.values()
                              for a,b in zip(meetings, meetings[1:]))
                    expected.append((tuple(sid for sid in ids if sid is not None), gap))
            source = catalog + 'CHOOSE A; CHOOSE B; OPTIONAL C; CONSTRAINTS { ' + required
            for mode, optimized in itertools.product(['MINIMIZE', 'MAXIMIZE'], [False, True]):
                with self.subTest(trial=trial, mode=mode, optimized=optimized):
                    result = run(source + f' {mode} idle_time(); }} GENERATE;', opt=optimized)
                    self.assertEqual(result.feasible, len(expected))
                    self.assertEqual(result.status, 'ACCEPT' if expected else 'UNSAT')
                    if expected:
                        choose = min if mode == 'MINIMIZE' else max
                        best = choose(expected, key=lambda entry: entry[1])
                        self.assertEqual((result.schedule.section_ids, result.execution.objective.value), best)

    def test_invalid_utf8_line_and_column(self):
        cases = [
            (b'\xff', (1, 1)),
            (b'\xef\xbb\xbf\xff', (1, 1)),
            ('// 한글\r\n// 📚'.encode('utf-8-sig') + b'\xf0\x9f', (2, 5)),
            (b'// first\r// second\n\t\xff', (3, 2)),
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'location.src'
            for data, (line, column) in cases:
                path.write_bytes(data)
                for phase in ['lex', 'parse', 'sema', 'ir']:
                    with self.subTest(data=data, phase=phase):
                        result = cli('--phase', phase, path)
                        self.assertEqual((result.returncode, result.stdout), (2, ''))
                        self.assertTrue(result.stderr.startswith(f'{path}:{line}:{column}: error[IN001]'))
                        self.assertEqual(len(result.stderr.splitlines()), 1)

    def test_evidence_tracks_boolean_witnesses(self):
        cases = [
            ('(travel_ok() OR TRUE) AND FALSE', False),
            ('(NOT travel_ok()) AND FALSE', False),
            ('NOT (travel_ok() OR TRUE)', False),
            ('(travel_ok() OR FALSE) AND TRUE', True),
            ('NOT NOT travel_ok()', True),
            ('(travel_ok() == TRUE) AND TRUE', True),
        ]
        for expression, expect_travel in cases:
            source = two('10:35', 'B', extra='CONSTRAINTS { REQUIRE ' + expression + '; }')
            for optimize in [False, True]:
                with self.subTest(expression=expression, optimize=optimize):
                    result = run(source, opt=optimize)
                    self.assertEqual(result.status, 'REJECT')
                    reasons = result.execution.violations
                    self.assertIn('ConstraintViolation', reasons[0])
                    self.assertEqual(any('MissingTravelInformation' in r for r in reasons), expect_travel)

    def test_static_rejection_skips_all_combinations(self):
        catalog = []
        for i in range(12):
            catalog.append(f'COURSE C{i} {{ CREDIT=(1,0,1); SECTION S {{ MEETING {{ DAY=MON; '
                           f'TIME=10:{i:02d}-10:{i+1:02d}; BUILDING="X"; }} }} }} OPTIONAL C{i};')
        for expression in ['FALSE', '1 + 1 == 3']:
            source = '\n'.join(catalog + [
                f'CONSTRAINTS {{ REQUIRE {expression}; REQUIRE free_day(FRI); }} GENERATE;'
            ])
            for optimize in [False, True]:
                result = run(source, opt=optimize)
                self.assertEqual((result.status, result.evaluated, result.pruned), ('UNSAT', 0, 1))
                self.assertIn('13:15', result.first_rejection[0])

    def test_static_rejection_preserves_dynamic_errors_and_check(self):
        mixed = 'CONSTRAINTS { REQUIRE FALSE; REQUIRE 1 / class_count(MON) == 0; } GENERATE;'
        for optimize in [False, True]:
            with self.assertRaises(CompilerError) as raised:
                run(mixed, opt=optimize)
            self.assertEqual(raised.exception.code, 'RUN001')
        fixed = run('CONSTRAINTS { REQUIRE FALSE; } CHECK;')
        self.assertEqual((fixed.status, fixed.evaluated), ('REJECT', 1))

    def test_aggregate_credit_limit(self):
        # big = 2**4095; big fits, and big + big needs 4097 bits.
        powers = ['LET p0 = 2;'] + [f'LET p{i} = p{i-1} * p{i-1};' for i in range(1, 12)]
        powers.append('LET big = ' + ' * '.join(f'p{i}' for i in range(12)) + ';')
        source = '\n'.join(powers) + '\n' + two().replace('CREDIT = (3,0,3)', 'CREDIT = (1,0,big)')
        for predicate in ['total_credits() > 0', 'total_credits() + 0 > 0', 'TRUE']:
            for optimize in [False, True]:
                with self.subTest(predicate=predicate, optimize=optimize):
                    src = source.replace('CHECK;', f'CONSTRAINTS {{ REQUIRE {predicate}; }} CHECK;')
                    with self.assertRaises(CompilerError) as raised:
                        run(src, opt=optimize)
                    self.assertEqual(raised.exception.code, 'RUN001')
                    self.assertEqual(run(src.replace('TAKE B.A01;', '')).status, 'ACCEPT')
        for text in [source.replace('10:30 - 12:00', '10:00 - 12:00'),
                     source.replace('CHECK;', 'CONSTRAINTS { REQUIRE FALSE; } CHECK;')]:
            for mode, optimize in itertools.product(['CHECK', 'GENERATE'], [False, True]):
                with self.subTest(mode=mode, optimize=optimize), self.assertRaises(CompilerError) as err:
                    run(text.replace('CHECK;', mode + ';'), opt=optimize)
                self.assertEqual(err.exception.code, 'RUN001')
        optional = source.replace('TAKE B.A01;', 'OPTIONAL B;').replace('CHECK;', 'GENERATE;')
        result = run(optional)
        self.assertEqual((result.status, result.errors, result.schedule.section_ids), ('ACCEPT', 1, (0,)))
