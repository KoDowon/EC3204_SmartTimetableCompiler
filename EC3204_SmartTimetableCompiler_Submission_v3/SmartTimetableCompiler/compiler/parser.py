"""Predictive recursive descent with one-token lookahead."""
from .tokens import K, LITERALS
from .diagnostics import CompilerError
from . import ast_nodes as A

COURSE_FIELDS = {K.CODE,K.NAME,K.CATEGORY,K.DEPARTMENT,K.CREDIT}
SECTION_FIELDS = {K.PROFESSOR,K.CAPACITY,K.ENROLLED,K.LANGUAGE}
MEETING_FIELDS = {K.DAY,K.TIME,K.BUILDING,K.ROOM,K.TYPE}
COMPARISONS = {K.EQ,K.NEQ,K.LT,K.LTE,K.GT,K.GTE}

class Parser:
    def __init__(self,tokens):
        self.tokens=tokens
        self.position=0
        self.expr_depth=0
        self.expr_nodes=0

    def peek(self): return self.tokens[self.position]
    def check(self,*kinds): return self.peek().kind in kinds
    def advance(self):
        token=self.peek()
        if token.kind != K.EOF: self.position+=1
        return token
    def match(self,*kinds):
        return self.advance() if self.check(*kinds) else None
    def expect(self,kind):
        if not self.check(kind):
            self.fail(f'expected {kind.name}, got {self.peek().kind.name}','SYN001')
        return self.advance()
    def fail(self,message,code='SYN002'):
        raise CompilerError(code,message,self.peek().span)

    def parse_program(self):
        statements=[]
        if self.match(K.SEMESTER):
            statements.append(A.Semester(A.Literal(self.expect(K.INTEGER)),A.Literal(self.expect(K.SEMESTER_LITERAL))))
            self.expect(K.SEMICOLON)
        dispatch={K.COURSE:self.parse_course,K.LET:self.parse_let,K.TRAVEL:self.parse_travel,
                  K.TAKE:self.parse_selection,K.CHOOSE:self.parse_selection,K.OPTIONAL:self.parse_selection,
                  K.CONSTRAINTS:self.parse_constraints}
        while not self.check(K.CHECK,K.GENERATE,K.EOF):
            fn=dispatch.get(self.peek().kind)
            if fn is None: self.fail('expected declaration, selection, constraints or execution mode')
            statements.append(fn())
        if not self.check(K.CHECK,K.GENERATE): self.fail('expected CHECK or GENERATE','SYN001')
        mode=self.advance(); self.expect(K.SEMICOLON); self.expect(K.EOF)
        return A.Program(statements,mode)

    def parse_course(self):
        self.expect(K.COURSE); name=self.expect(K.IDENTIFIER); self.expect(K.LBRACE)
        fields=[]; sections=[]
        while not self.check(K.RBRACE):
            if self.check(K.SECTION): sections.append(self.parse_section())
            elif self.peek().kind in COURSE_FIELDS: fields.append(self.parse_field())
            else: self.fail('expected course field, SECTION or closing brace')
        if not sections: self.fail('COURSE requires at least one SECTION')
        self.expect(K.RBRACE)
        return A.Course(name,fields,sections)

    def parse_section(self):
        self.expect(K.SECTION); name=self.expect(K.IDENTIFIER); self.expect(K.LBRACE)
        fields=[]; meetings=[]
        while not self.check(K.RBRACE):
            if self.check(K.MEETING): meetings.append(self.parse_meeting())
            elif self.peek().kind in SECTION_FIELDS: fields.append(self.parse_field())
            else: self.fail('expected section field, MEETING or closing brace')
        if not meetings: self.fail('SECTION requires at least one MEETING')
        self.expect(K.RBRACE)
        return A.Section(name,fields,meetings)

    def parse_meeting(self):
        start=self.expect(K.MEETING); self.expect(K.LBRACE); fields=[]
        while not self.check(K.RBRACE):
            if self.peek().kind not in MEETING_FIELDS: self.fail('expected meeting field or closing brace')
            fields.append(self.parse_field())
        self.expect(K.RBRACE)
        return A.Meeting(start.span,fields)

    def parse_field(self):
        token=self.advance(); self.expect(K.ASSIGN)
        if token.kind == K.TIME:
            start=A.Literal(self.expect(K.TIME_LITERAL)); self.expect(K.MINUS)
            value=A.TimeRange(start,A.Literal(self.expect(K.TIME_LITERAL)))
        elif token.kind == K.CREDIT:
            self.expect(K.LPAREN); value=[self.expression()]
            for _ in range(2): self.expect(K.COMMA); value.append(self.expression())
            self.expect(K.RPAREN)
        else: value=self.expression()
        self.expect(K.SEMICOLON)
        return A.Field(token,value)

    def parse_let(self):
        self.expect(K.LET); name=self.expect(K.IDENTIFIER); self.expect(K.ASSIGN)
        expr=self.expression(); self.expect(K.SEMICOLON)
        return A.Let(name,expr)

    def parse_selection(self):
        mode=self.advance(); course=self.expect(K.IDENTIFIER); section=None
        if mode.kind == K.TAKE:
            self.expect(K.DOT); section=self.expect(K.IDENTIFIER)
        self.expect(K.SEMICOLON)
        return A.Selection(mode,course,section)

    def parse_travel(self):
        start=self.expect(K.TRAVEL); self.expect(K.LPAREN)
        a=A.Literal(self.expect(K.STRING)); self.expect(K.COMMA); b=A.Literal(self.expect(K.STRING))
        self.expect(K.RPAREN); self.expect(K.ASSIGN); d=A.Literal(self.expect(K.DURATION)); self.expect(K.SEMICOLON)
        return A.Travel(start.span,a,b,d)

    def parse_constraints(self):
        start=self.expect(K.CONSTRAINTS); self.expect(K.LBRACE); statements=[]
        while not self.check(K.RBRACE):
            if self.match(K.REQUIRE):
                tok=self.tokens[self.position-1]; statements.append(A.Require(tok.span,self.expression()))
            elif (tok:=self.match(K.MINIMIZE,K.MAXIMIZE)):
                statements.append(A.Objective(tok,self.expression()))
            else: self.fail('expected REQUIRE, MINIMIZE, MAXIMIZE or closing brace')
            self.expect(K.SEMICOLON)
        if not statements: self.fail('empty CONSTRAINTS block')
        self.expect(K.RBRACE)
        return A.Constraints(start.span,statements)

    def expression(self):
        if self.expr_depth == 0: self.expr_nodes=0
        self.expr_depth+=1
        if self.expr_depth>32: self.fail('expression nesting exceeds 32','SYN003')
        try: return self.parse_or()
        finally: self.expr_depth-=1

    def node(self,node):
        self.expr_nodes+=1
        if self.expr_nodes>128: self.fail('expression exceeds 128 nodes','SYN003')
        return node

    def chain(self,child,kinds):
        left=child()
        while self.peek().kind in kinds:
            op=self.advance(); left=self.node(A.Binary(op,left,child()))
        return left
    def parse_or(self): return self.chain(self.parse_and,{K.OR})
    def parse_and(self): return self.chain(self.parse_not,{K.AND})
    def parse_not(self):
        ops=[]
        while (op:=self.match(K.NOT)):
            ops.append(op)
            if len(ops)>32: self.fail('NOT nesting exceeds 32','SYN003')
        expr=self.parse_comparison()
        for op in reversed(ops): expr=self.node(A.Unary(op,expr))
        return expr
    def parse_comparison(self):
        left=self.parse_sum()
        if self.peek().kind in COMPARISONS:
            op=self.advance(); return self.node(A.Binary(op,left,self.parse_sum()))
        return left
    def parse_sum(self): return self.chain(self.parse_product,{K.PLUS,K.MINUS})
    def parse_product(self): return self.chain(self.parse_primary,{K.MULTIPLY,K.DIVIDE})
    def parse_primary(self):
        if self.peek().kind in LITERALS: return self.node(A.Literal(self.advance()))
        if (name:=self.match(K.IDENTIFIER)):
            if not self.match(K.LPAREN): return self.node(A.Name(name))
            args=[]
            if not self.check(K.RPAREN):
                args.append(self.expression())
                while self.match(K.COMMA): args.append(self.expression())
            self.expect(K.RPAREN)
            return self.node(A.Call(name,args))
        if self.match(K.LPAREN):
            expr=self.expression(); self.expect(K.RPAREN); return expr
        self.fail('expected expression')

def parse(tokens): return Parser(tokens).parse_program()
