from dataclasses import dataclass
from . import ast_nodes as A
from .tokens import K
from .type_system import Type,Const,NUMBERS,OPCODES,SIGNATURES,literal,result_type,calculate,display_value
from .symbol_table import SymbolTable
from .diagnostics import CompilerError, single_line, text_value

FIELD_TYPES={K.CODE:Type.STRING,K.NAME:Type.STRING,K.CATEGORY:Type.CATEGORY,K.DEPARTMENT:Type.STRING,
             K.PROFESSOR:Type.STRING,K.CAPACITY:Type.INT,K.ENROLLED:Type.INT,K.LANGUAGE:Type.STRING,
             K.DAY:Type.DAY,K.BUILDING:Type.STRING,K.ROOM:Type.STRING,K.TYPE:Type.MEETING_TYPE}

@dataclass
class CheckedProgram:
    program: A.Program
    symbols: SymbolTable
    types: dict
    constants: dict
    fields: dict
    selections: dict
    travel: dict
    objective: object
    semester: object

def check_label(value, field, span, code):
    if not value or value != value.strip() or '\u200b' in value or '\ufeff' in value:
        raise CompilerError(code, f'{field} must be nonempty, without surrounding whitespace, '
                            'U+200B or U+FEFF', span)


class SemanticAnalyzer:
    def __init__(self):
        self.symbols=SymbolTable(); self.types={}; self.constants={}; self.fields={}
        self.selections={}; self.travel={}; self.objective=None; self.semester=None
        self.code_names=set()

    def infer(self,node):
        """Annotate each expression with type, plus its static value if known."""
        if node in self.types: return self.types[node]
        value=None
        if isinstance(node,A.Literal): value=literal(node.token); t=value.type
        elif isinstance(node,A.Name):
            name=node.token.text
            if name in self.symbols.constants: value=self.symbols.constants[name]
            elif name in self.symbols.courses: value=Const(Type.COURSE,self.symbols.courses[name].id)
            else: raise CompilerError('SEM009',f'unknown name {name!r}',node.span)
            t=value.type
        elif isinstance(node,A.Call):
            signature=SIGNATURES.get(node.token.text)
            if signature is None: raise CompilerError('SEM012',f'unknown function {node.token.text!r}',node.span)
            expected,t=signature
            if len(node.arguments)!=len(expected): raise CompilerError('SEM013',f'{node.token.text} expects {len(expected)} argument(s)',node.span)
            for arg,typ in zip(node.arguments,expected):
                actual=self.infer(arg)
                if actual!=typ: raise CompilerError('SEM003',f'{node.token.text}: expected {typ.value}, got {actual.value}',arg.span)
            if node.token.text=='free' and all(a in self.constants for a in node.arguments[1:]):
                if self.constants[node.arguments[1]].value>=self.constants[node.arguments[2]].value:
                    raise CompilerError('SEM007','free() requires start < end',node.arguments[1].span)
        elif isinstance(node,(A.Binary,A.Unary)):
            args=[node.left,node.right] if isinstance(node,A.Binary) else [node.operand]
            op=OPCODES[node.operator.kind]
            t=result_type(op,[self.infer(a) for a in args],node.span)
            if op=='DIV' and args[1] in self.constants and self.constants[args[1]].value==0:
                raise CompilerError('SEM016','division by zero',node.span)
            if all(a in self.constants for a in args): value=calculate(op,[self.constants[a] for a in args],node.span)
        else: raise TypeError(type(node))
        self.types[node]=t
        if value is not None: self.constants[node]=value
        return t

    def static(self,node,expected=None,code='SEM017'):
        typ=self.infer(node)
        allowed=expected if isinstance(expected,set) else {expected}
        if expected is not None and typ not in allowed:
            raise CompilerError('SEM017',f'expected {"/".join(sorted(t.value for t in allowed))}, got {typ.value}',node.span)
        if node not in self.constants: raise CompilerError(code,'expected a compile-time constant',node.span)
        return self.constants[node]

    def check_fields(self,fields,required,span):
        values={}
        for f in fields:
            k=f.token.kind
            if k in values: raise CompilerError('SEM011',f'duplicate field {k.name}',f.token.span)
            if k==K.CREDIT:
                a,b,c=[self.static(x,NUMBERS) for x in f.value]
                if a.type!=Type.INT or b.type!=Type.INT: raise CompilerError('SEM017','lecture and lab hours must be integers',f.token.span)
                if min(a.value,b.value,c.value)<0: raise CompilerError('SEM018','credit components must be nonnegative',f.token.span)
                v=(a.value,b.value,c.value)
            elif k==K.TIME:
                a=self.static(f.value.start,Type.TIME).value; b=self.static(f.value.end,Type.TIME).value
                if a>=b: raise CompilerError('SEM007','meeting requires start < end',f.value.start.span)
                v=(a,b)
            else:
                v=self.static(f.value,FIELD_TYPES[k]).value
                if k in (K.CAPACITY,K.ENROLLED) and v<0: raise CompilerError('SEM018',f'{k.name} must be nonnegative',f.value.span)
                if k in (K.CODE, K.BUILDING, K.ROOM):
                    check_label(v, k.name, f.value.span, 'SEM018')
            values[k]=v
        missing=required-values.keys()
        if missing: raise CompilerError('SEM010','missing field(s): '+', '.join(sorted(k.name for k in missing)),span)
        return values

    def check_course(self,decl):
        f=self.check_fields(decl.fields,{K.CREDIT},decl.name.span)
        if K.CODE in f:
            if f[K.CODE] in self.code_names: raise CompilerError('SEM005',f'duplicate course code {f[K.CODE]!r}',decl.name.span)
            self.code_names.add(f[K.CODE])
        self.fields[id(decl)]=f
        for s in decl.sections:
            sf=self.check_fields(s.fields,set(),s.name.span)
            # Overbooking can occur in real data; seats_available() rejects it instead.
            self.fields[id(s)]=sf
            for m in s.meetings: self.fields[id(m)]=self.check_fields(m.fields,{K.DAY,K.TIME,K.BUILDING},m.span)

    def analyze(self,program):
        for d in program.statements:
            if isinstance(d,A.Course): self.symbols.declare_course(d)
        for d in program.statements:
            if isinstance(d,A.Semester):
                year=self.static(d.year,Type.INT).value; term=self.static(d.term,Type.SEMESTER).value
                if not 1<=year<=9999: raise CompilerError('SEM018','semester year must be 1–9999',d.year.span)
                self.semester=(year,term)
            elif isinstance(d,A.Course): self.check_course(d)
            elif isinstance(d,A.Let):
                value=self.static(d.expression,code='SEM015'); self.symbols.declare_constant(d.name,value)
            elif isinstance(d,A.Selection):
                course=self.symbols.lookup_course(d.course)
                if course.id in self.selections: raise CompilerError('SEM014','course already selected',d.course.span)
                if d.mode.kind!=K.TAKE and program.mode.kind==K.CHECK: raise CompilerError('SEM019','CHECK requires fixed TAKE selections',d.mode.span)
                if d.mode.kind==K.TAKE: options=(self.symbols.lookup_section(d.course,d.section).id,)
                else: options=tuple(s.id for s in course.sections.values())+( (None,) if d.mode.kind==K.OPTIONAL else () )
                self.selections[course.id]=options
            elif isinstance(d,A.Travel):
                a=self.static(d.source).value; b=self.static(d.target).value; v=self.static(d.duration).value
                check_label(a, 'TRAVEL source', d.source.span, 'SEM020')
                check_label(b, 'TRAVEL target', d.target.span, 'SEM020')
                key=tuple(sorted((a,b)))
                if a==b and v!=0 or key in self.travel:
                    raise CompilerError('SEM020','invalid or duplicate symmetric TRAVEL declaration',d.span)
                self.travel[key]=v
            elif isinstance(d,A.Constraints):
                for s in d.statements:
                    typ=self.infer(s.expression)
                    if isinstance(s,A.Require):
                        if typ!=Type.BOOL: raise CompilerError('SEM004',f'REQUIRE expects Bool, got {typ.value}',s.expression.span)
                    else:
                        if self.objective is not None or program.mode.kind!=K.GENERATE:
                            raise CompilerError('SEM021','one objective allowed, only with GENERATE',s.mode.span)
                        if typ not in NUMBERS|{Type.DURATION}: raise CompilerError('SEM021','objective must be numeric or Duration',s.expression.span)
                        self.objective=s
        return CheckedProgram(program,self.symbols,self.types,self.constants,self.fields,self.selections,self.travel,self.objective,self.semester)

def analyze(program): return SemanticAnalyzer().analyze(program)

def format_sema(checked):
    lines=['SYMBOL TABLE']
    for name,c in checked.symbols.courses.items():
        lines.append(f'course#{c.id} {name}')
        for sn,s in c.sections.items(): lines.append(f'  section#{s.id} {sn}')
    for name,v in checked.symbols.constants.items():
        value = text_value(v.value) if v.type == Type.STRING else display_value(v.value)
        lines.append(f'constant {name}: {v.type.value} = {value}')
    lines.append('RESOLVED SELECTIONS')
    for c,options in checked.selections.items(): lines.append(f'course#{c} -> '+', '.join('none' if s is None else f'section#{s}' for s in options))
    lines.append('TYPED EXPRESSIONS')
    for n,t in checked.types.items():
        from .ast_printer import expression_text
        lines.append(f'{n.span.line}:{n.span.column} {expression_text(n)} : {t.value}')
    lines.append('SEMANTIC ANALYSIS: PASS')
    return '\n'.join(map(single_line, lines))
