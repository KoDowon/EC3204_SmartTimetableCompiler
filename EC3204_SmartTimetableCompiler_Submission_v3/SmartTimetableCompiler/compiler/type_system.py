from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from .tokens import K, DAYS
from .diagnostics import CompilerError

class Type(str,Enum):
    INT='Int'; DECIMAL='Decimal'; BOOL='Bool'; STRING='String'; DAY='Day'; TIME='Time'
    DURATION='Duration'; COURSE='Course'; CATEGORY='Category'; SEMESTER='Semester'; MEETING_TYPE='MeetingType'

@dataclass(frozen=True)
class Const:
    type: Type
    value: object

LITERAL_TYPES={K.INTEGER:Type.INT,K.DECIMAL:Type.DECIMAL,K.BOOLEAN:Type.BOOL,K.STRING:Type.STRING,
               K.DAY_LITERAL:Type.DAY,K.TIME_LITERAL:Type.TIME,K.DURATION:Type.DURATION,
               K.CATEGORY_LITERAL:Type.CATEGORY,K.SEMESTER_LITERAL:Type.SEMESTER,K.MEETING_TYPE_LITERAL:Type.MEETING_TYPE}
OPCODES={K.PLUS:'ADD',K.MINUS:'SUB',K.MULTIPLY:'MUL',K.DIVIDE:'DIV',K.EQ:'EQ',K.NEQ:'NE',K.LT:'LT',K.LTE:'LE',K.GT:'GT',K.GTE:'GE',K.AND:'AND',K.OR:'OR',K.NOT:'NOT'}
NUMBERS={Type.INT,Type.DECIMAL}
NUMERIC_BIT_LIMIT = 4096
ORDERED=NUMBERS|{Type.TIME,Type.DURATION}
TIME_RULES={('ADD',Type.TIME,Type.DURATION):Type.TIME,('ADD',Type.DURATION,Type.TIME):Type.TIME,
            ('SUB',Type.TIME,Type.DURATION):Type.TIME,('SUB',Type.TIME,Type.TIME):Type.DURATION,
            ('ADD',Type.DURATION,Type.DURATION):Type.DURATION,('SUB',Type.DURATION,Type.DURATION):Type.DURATION}

def literal(token):
    t=LITERAL_TYPES[token.kind]; v=token.value
    if t==Type.TIME:
        h,m=v
        if not (0<=h<=23 and 0<=m<=59): raise CompilerError('SEM006',f'invalid clock time {token.text}',token.span)
        v=h*60+m
    elif t==Type.DAY: v=DAYS.index(v)
    return Const(t,v)

def result_type(op,types,span):
    a=types[0]; b=types[1] if len(types)>1 else None
    result=None
    if op=='NOT' and a==Type.BOOL: result=Type.BOOL
    elif op in ('AND','OR') and a==b==Type.BOOL: result=Type.BOOL
    elif op in ('ADD','SUB','MUL','DIV') and a in NUMBERS and b in NUMBERS:
        result=Type.DECIMAL if Type.DECIMAL in types else Type.INT
    elif (op,a,b) in TIME_RULES: result=TIME_RULES[op,a,b]
    elif op in ('EQ','NE') and (a==b or a in NUMBERS and b in NUMBERS): result=Type.BOOL
    elif op in ('LT','LE','GT','GE') and (a==b and a in ORDERED or a in NUMBERS and b in NUMBERS): result=Type.BOOL
    if result is None: raise CompilerError('SEM008',f'{op} not defined for '+', '.join(t.value for t in types),span)
    return result

def calculate(op,args,span,error_code='SEM016'):
    """Single pure arithmetic implementation for semantic checks, optimizer and VM."""
    t=result_type(op,[a.type for a in args],span); x=args[0].value; y=args[1].value if len(args)>1 else None
    if op=='ADD': v=x+y
    elif op=='SUB': v=x-y
    elif op=='MUL': v=x*y
    elif op=='DIV':
        if y==0: raise CompilerError(error_code,'division by zero',span)
        v=x//y if t==Type.INT else Fraction(x)/Fraction(y)
    elif op=='EQ': v=x==y
    elif op=='NE': v=x!=y
    elif op=='LT': v=x<y
    elif op=='LE': v=x<=y
    elif op=='GT': v=x>y
    elif op=='GE': v=x>=y
    elif op=='AND': v=x and y
    elif op=='OR': v=x or y
    elif op=='NOT': v=not x
    else: raise ValueError(op)
    if t==Type.TIME and not 0<=v<=1440: raise CompilerError(error_code,'clock arithmetic outside 00:00–24:00',span)
    if t==Type.DECIMAL: v=Fraction(v)
    if t in NUMBERS | {Type.DURATION}:
        check_numeric_limit(v, span, error_code)
    return Const(t,v)


def check_numeric_limit(value, span, error_code):
    exact = Fraction(value)
    if max(exact.numerator.bit_length(), exact.denominator.bit_length()) > NUMERIC_BIT_LIMIT:
        raise CompilerError(error_code, f'numeric result exceeds {NUMERIC_BIT_LIMIT}-bit limit', span)

def display_value(v):
    if isinstance(v,Fraction): return str(v.numerator) if v.denominator==1 else str(v)
    return v

SIGNATURES={
    'total_credits':((),Type.DECIMAL), 'credits':((Type.COURSE,),Type.DECIMAL),
    'free_day':((Type.DAY,),Type.BOOL), 'free':((Type.DAY,Type.TIME,Type.TIME),Type.BOOL),
    'first_class':((Type.DAY,),Type.TIME),'last_class':((Type.DAY,),Type.TIME),
    'class_count':((Type.DAY,),Type.INT),'selected':((Type.COURSE,),Type.BOOL),
    'idle_time':((),Type.DURATION),'min_gap':((),Type.DURATION),
    'no_overlap':((),Type.BOOL),'no_room_conflict':((),Type.BOOL),'catalog_rooms_ok':((),Type.BOOL),
    'travel_ok':((),Type.BOOL),'seats_available':((),Type.BOOL),
}
