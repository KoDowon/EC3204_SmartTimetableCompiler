import unittest
from pathlib import Path
from fractions import Fraction
from compiler.lexer import tokenize
from compiler.tokens import K
from compiler.parser import parse
from compiler.ast_printer import expression_text
from compiler.semantic import analyze
from compiler.diagnostics import CompilerError
from compiler.ir_generator import lower
from compiler.ir import format_ir
from compiler.optimizer import optimize
from compiler.grammar import audit
from backend.solver import solve
from backend.schedule import build_schedule
from backend.ir_executor import execute
from backend.exporter import to_dict

ROOT=Path(__file__).resolve().parents[1]
BASE=(ROOT/'examples/base.src').read_text(encoding='utf-8')
FULL=(ROOT/'examples/valid/generate.src').read_text(encoding='utf-8')

def compile_source(text): return lower(analyze(parse(tokenize(text,'test.src'))))

def run(text,opt=True):
    ir=compile_source(text)
    return solve(optimize(ir) if opt else ir)

def two(start='10:30',building='A',travel='',extra='',day='MON',mode='CHECK'):
    return f'''COURSE A {{ CREDIT = (3,0,3); SECTION A01 {{ MEETING {{ DAY = MON; TIME = 09:00 - 10:30; BUILDING = "A"; ROOM = "1"; }} }} }}
COURSE B {{ CREDIT = (3,0,3); SECTION A01 {{ MEETING {{ DAY = {day}; TIME = {start} - 12:00; BUILDING = "{building}"; ROOM = "1"; }} }} }}
{travel}
TAKE A.A01; TAKE B.A01;
{extra}
{mode};'''

class LexerTests(unittest.TestCase):
    def test_locations(self):
        t=tokenize('LET limit = 18;')
        self.assertEqual([x.span.column for x in t],[1,5,11,13,15,16])
    def test_longest(self):
        ts=tokenize('COURSES COURSE A01 >= == 15min 09:30 2.5')
        self.assertEqual([x.kind for x in ts],[K.IDENTIFIER,K.COURSE,K.IDENTIFIER,K.GTE,K.EQ,K.DURATION,K.TIME_LITERAL,K.DECIMAL,K.EOF])
        self.assertEqual(ts[-2].value,Fraction(5,2))
    def test_unicode_comments(self):
        ts=tokenize('/* comment\r\n*/\n"한글\\n\\\"" //tail')
        self.assertEqual(ts[0].value,'한글\n"'); self.assertEqual(ts[0].span.line,3)
    def test_all_punctuation(self):
        self.assertEqual([t.kind for t in tokenize('= <> + - * / { } ( ) , . ; != <= >= ==')],
          [K.ASSIGN,K.LT,K.GT,K.PLUS,K.MINUS,K.MULTIPLY,K.DIVIDE,K.LBRACE,K.RBRACE,K.LPAREN,K.RPAREN,K.COMMA,K.DOT,K.SEMICOLON,K.NEQ,K.LTE,K.GTE,K.EQ,K.EOF])
    def test_invalid_numbers(self):
        for x in ['9:30','09:xx','09:300','15mi','15minx','18abc','3.','12:00min','9'*129]:
            with self.subTest(x=x),self.assertRaises(CompilerError): tokenize(x)
    def test_empty_scanner(self): self.assertEqual([x.kind for x in tokenize(' // hi')],[K.EOF])
    def test_time_lexical_semantic_boundary(self): self.assertEqual(tokenize('25:90')[0].kind,K.TIME_LITERAL)

class ParserTests(unittest.TestCase):
    def test_precedence(self):
        for expr,tree in [('1+2*3','(+ 1 (* 2 3))'),('(1+2)*3','(* (+ 1 2) 3)'),('8-4-2','(- (- 8 4) 2)'),('TRUE OR FALSE AND FALSE','(OR TRUE (AND FALSE FALSE))'),('NOT 3 >= 4','(NOT (>= 3 4))')]:
            with self.subTest(expr=expr):
                ast=parse(tokenize('LET x = '+expr+'; CHECK;'))
                self.assertEqual(expression_text(ast.statements[0].expression),tree)
    def test_nested(self):
        a=parse(tokenize(FULL)); c=a.statements[1]
        self.assertEqual(len(c.sections),2); self.assertEqual(len(c.sections[0].meetings),2)
    def test_no_chained_comparison(self):
        with self.assertRaises(CompilerError): parse(tokenize('LET x=1<2<3; CHECK;'))
    def test_first_follow(self):
        first,follow,table,conflicts=audit(); self.assertFalse(conflicts); self.assertIn('IDENTIFIER',first['primary']); self.assertIn('SEMICOLON',follow['expr']); self.assertGreater(len(table),100)
    def test_depth_boundary(self):
        self.assertEqual(run('LET x='+'('*31+'1'+')'*31+'; CHECK;').status,'ACCEPT')
        with self.assertRaises(CompilerError): compile_source('LET x='+'('*33+'1'+')'*33+'; CHECK;')
    def test_extra_after_mode(self):
        with self.assertRaises(CompilerError): parse(tokenize('CHECK; CHECK;'))

class SemanticTests(unittest.TestCase):
    def test_section_scopes(self):
        c=analyze(parse(tokenize(FULL))); self.assertEqual(c.symbols.courses['Compiler'].sections['A01'].id,0); self.assertEqual(c.symbols.courses['Networks'].sections['A01'].id,2)
    def test_constant_and_forward_course(self):
        text='TAKE A.A01; LET n=3; COURSE A { CREDIT=(n,0,n); SECTION A01 { MEETING { DAY=MON; TIME=09:00-10:00; BUILDING="A"; } } } CHECK;'
        self.assertEqual(run(text).schedule.total_credits,3)
    def test_const_order(self):
        with self.assertRaises(CompilerError) as e: compile_source('LET a=b; LET b=1; CHECK;')
        self.assertEqual(e.exception.code,'SEM009')
    def test_units(self):
        self.assertEqual(run('LET t=09:00+30min; CONSTRAINTS { REQUIRE t==09:30 AND 10:00-09:00==60min; } CHECK;').status,'ACCEPT')
    def test_type_mismatches(self):
        for expr in ['09:00+10:00','TRUE+1','NOT 18','MON>=TUE','09:00>=3']:
            with self.subTest(expr=expr),self.assertRaises(CompilerError): compile_source(f'LET x={expr}; CHECK;')
    def test_runtime_call_not_static(self):
        with self.assertRaises(CompilerError) as e: compile_source('LET a=total_credits(); CHECK;')
        self.assertEqual(e.exception.code,'SEM015')

class IRTests(unittest.TestCase):
    def test_lowering(self):
        ir=compile_source(BASE); m=ir.schedule.sections[0].meetings[0]
        self.assertEqual((m.day,m.start,m.end),(0,540,630)); self.assertEqual([x.opcode for x in ir.instructions],['MUL','ADD','CALL','LE','CALL','AND','ASSERT'])
    def test_folding(self):
        ir=optimize(compile_source(BASE)); self.assertEqual(len(ir.instructions),5); self.assertIn('Int(7)',format_ir(ir))
    def test_cse(self):
        ir=compile_source('CONSTRAINTS { REQUIRE total_credits()>=0 AND total_credits()<=18; } CHECK;')
        self.assertEqual(sum(i.opcode=='CALL' for i in optimize(ir).instructions),1)
    def test_equivalence(self):
        for text in [BASE,FULL,two('10:29'),two('10:30'),two('10:35','B','TRAVEL ("A","B")=15min;','CONSTRAINTS { REQUIRE travel_ok(); }')]:
            with self.subTest(text=text[:20]): self.assertEqual(to_dict(run(text,False)),to_dict(run(text,True)))
    def test_eager_runtime_error(self):
        text='CONSTRAINTS { REQUIRE TRUE OR 1/class_count(MON)==1; } CHECK;'
        for opt in (True,False):
            with self.assertRaises(CompilerError) as e: run(text,opt)
            self.assertEqual(e.exception.code,'RUN001')

class BackendTests(unittest.TestCase):
    def test_overlap_and_boundary(self):
        for start,status in [('10:29','REJECT'),('10:30','ACCEPT'),('10:31','ACCEPT')]:
            with self.subTest(start=start): self.assertEqual(run(two(start)).status,status)
    def test_travel_boundary(self):
        for start,status in [('10:44','REJECT'),('10:45','ACCEPT'),('10:46','ACCEPT')]:
            with self.subTest(start=start): self.assertEqual(run(two(start,'B','TRAVEL ("B","A")=15min;','CONSTRAINTS { REQUIRE travel_ok(); }')).status,status)
    def test_different_days(self): self.assertEqual(run(two('09:00','B',extra='CONSTRAINTS { REQUIRE travel_ok(); }',day='TUE')).status,'ACCEPT')
    def test_missing_travel(self):
        r=run(two('10:45','B',extra='CONSTRAINTS { REQUIRE travel_ok(); }')); self.assertEqual(r.status,'REJECT'); self.assertTrue(any('MissingTravelInformation' in v for v in r.execution.violations))
    def test_boolean_composition(self):
        r=run(two('10:35','B',extra='CONSTRAINTS { REQUIRE travel_ok() OR free_day(FRI); }')); self.assertEqual(r.status,'ACCEPT'); self.assertEqual(r.execution.violations,[])
    def test_catalog_rooms(self):
        text=two('10:00').replace('TAKE A.A01; TAKE B.A01;','TAKE A.A01;').replace('CHECK;','CONSTRAINTS { REQUIRE catalog_rooms_ok(); } CHECK;')
        r=run(text); self.assertEqual(r.status,'REJECT'); self.assertTrue(any('RoomConflict' in v for v in r.execution.violations))
    def test_seats_missing(self): self.assertEqual(run(BASE.replace('free_day(FRI)','seats_available()')).status,'REJECT')
    def test_generation(self):
        r=run(FULL); self.assertEqual(r.status,'ACCEPT'); self.assertEqual(r.schedule.section_ids,(1,2)); self.assertEqual(r.schedule.total_credits,6); self.assertEqual(r.execution.objective.value,110)
    def test_objective_compares_multiple_feasible_candidates(self):
        text=FULL.replace('TRAVEL ("C2", "C3") = 15min;', 'TRAVEL ("C2", "C3") = 0min;').replace('LET min_break = 10min;', 'LET min_break = 0min;')
        r=run(text)
        self.assertEqual(r.feasible,2); self.assertEqual(r.schedule.section_ids,(0,2)); self.assertEqual(r.execution.objective.value,10)
        r=run(text.replace('MINIMIZE idle_time();','MAXIMIZE idle_time();'))
        self.assertEqual(r.schedule.section_ids,(1,2)); self.assertEqual(r.execution.objective.value,110)
    def test_unsat(self): self.assertEqual(run(FULL.replace('free_day(FRI)','free_day(MON)')).status,'UNSAT')
    def test_optional_and_max(self):
        text=FULL.replace('CHOOSE Networks;','OPTIONAL Networks;').replace('MINIMIZE idle_time();','MAXIMIZE total_credits();')
        self.assertEqual(run(text).schedule.total_credits,6)
    def test_optional_can_skip(self):
        text=two('10:00').replace('TAKE B.A01;','OPTIONAL B;').replace('CHECK;','GENERATE;')
        r=run(text); self.assertEqual(r.schedule.section_ids,(0,)); self.assertEqual(r.pruned,1)
    def test_fractional_credit(self): self.assertEqual(run(BASE.replace('(3, 0, 3)','(3, 0, 2.5)')).schedule.total_credits,Fraction(5,2))
    def test_sentinels(self): self.assertEqual(run('CONSTRAINTS { REQUIRE first_class(MON)>23:59 AND last_class(MON)==00:00 AND min_gap()==1440min; } CHECK;').status,'ACCEPT')
    def test_executor_direct(self):
        ir=compile_source(BASE); self.assertEqual(execute(ir,build_schedule(ir.schedule,[0])).assertions,[True])
