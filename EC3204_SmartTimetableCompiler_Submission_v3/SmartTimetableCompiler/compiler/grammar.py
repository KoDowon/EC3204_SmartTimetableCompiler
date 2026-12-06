"""CFG for the predictive parser, and executable FIRST/FOLLOW/LL(1) audit.
Cardinality requirements are encoded; semantic field requirements are not CFG rules.
"""
from .tokens import K,LITERALS
from .parser import COURSE_FIELDS,SECTION_FIELDS,MEETING_FIELDS,COMPARISONS

# Nonterminals are lowercase; terminals are TokenKind names. Empty tuple is epsilon.
G={
 'program':[('semester_opt','statements','mode','SEMICOLON','EOF')],
 'semester_opt':[('SEMESTER','INTEGER','SEMESTER_LITERAL','SEMICOLON'),()],
 'statements':[('statement','statements'),()],
 'statement':[(x,) for x in ('course','let','selection','travel','constraints')],
 'mode':[('CHECK',),('GENERATE',)],
 'course':[('COURSE','IDENTIFIER','LBRACE','course_before','RBRACE')],
 'course_before':[('course_field','course_before'),('section','course_after')],
 'course_after':[('course_field','course_after'),('section','course_after'),()],
 'section':[('SECTION','IDENTIFIER','LBRACE','section_before','RBRACE')],
 'section_before':[('section_field','section_before'),('meeting','section_after')],
 'section_after':[('section_field','section_after'),('meeting','section_after'),()],
 'meeting':[('MEETING','LBRACE','meeting_fields','RBRACE')],
 'meeting_fields':[('meeting_field','meeting_fields'),()],
 'course_field':[(k.name,'ASSIGN','expr','SEMICOLON') for k in sorted(COURSE_FIELDS-{K.CREDIT},key=lambda x:x.name)]+[('CREDIT','ASSIGN','LPAREN','expr','COMMA','expr','COMMA','expr','RPAREN','SEMICOLON')],
 'section_field':[(k.name,'ASSIGN','expr','SEMICOLON') for k in sorted(SECTION_FIELDS,key=lambda x:x.name)],
 'meeting_field':[(k.name,'ASSIGN','expr','SEMICOLON') for k in sorted(MEETING_FIELDS-{K.TIME},key=lambda x:x.name)]+[('TIME','ASSIGN','TIME_LITERAL','MINUS','TIME_LITERAL','SEMICOLON')],
 'let':[('LET','IDENTIFIER','ASSIGN','expr','SEMICOLON')],
 'selection':[('TAKE','IDENTIFIER','DOT','IDENTIFIER','SEMICOLON'),('CHOOSE','IDENTIFIER','SEMICOLON'),('OPTIONAL','IDENTIFIER','SEMICOLON')],
 'travel':[('TRAVEL','LPAREN','STRING','COMMA','STRING','RPAREN','ASSIGN','DURATION','SEMICOLON')],
 'constraints':[('CONSTRAINTS','LBRACE','constraint','constraint_tail','RBRACE')],
 'constraint_tail':[('constraint','constraint_tail'),()],
 'constraint':[(k,'expr','SEMICOLON') for k in ('REQUIRE','MINIMIZE','MAXIMIZE')],
 'expr':[('or_expr',)], 'or_expr':[('and_expr','or_tail')], 'or_tail':[('OR','and_expr','or_tail'),()],
 'and_expr':[('not_expr','and_tail')], 'and_tail':[('AND','not_expr','and_tail'),()],
 'not_expr':[('NOT','not_expr'),('comparison',)],
 'comparison':[('sum','comparison_tail')], 'comparison_tail':[('comp_op','sum'),()],
 'comp_op':[(k.name,) for k in sorted(COMPARISONS,key=lambda x:x.name)],
 'sum':[('product','sum_tail')], 'sum_tail':[('PLUS','product','sum_tail'),('MINUS','product','sum_tail'),()],
 'product':[('primary','product_tail')], 'product_tail':[('MULTIPLY','primary','product_tail'),('DIVIDE','primary','product_tail'),()],
 'primary':[('literal',),('IDENTIFIER','call_opt'),('LPAREN','expr','RPAREN')],
 'literal':[(k.name,) for k in sorted(LITERALS,key=lambda x:x.name)],
 'call_opt':[('LPAREN','args_opt','RPAREN'),()], 'args_opt':[('expr','args_tail'),()],
 'args_tail':[('COMMA','expr','args_tail'),()],
}
EPS='ε'

def first_sequence(seq,first):
    out=set()
    for s in seq:
        f=first.get(s,{s}); out|=f-{EPS}
        if EPS not in f: return out
    return out|{EPS}

def audit():
    first={n:set() for n in G}; follow={n:set() for n in G}; follow['program'].add('$')
    changed=True
    while changed:
        changed=False
        for n,rules in G.items():
            for r in rules:
                add=first_sequence(r,first)-first[n]
                if add: first[n]|=add; changed=True
    changed=True
    while changed:
        changed=False
        for n,rules in G.items():
            for r in rules:
                for i,s in enumerate(r):
                    if s not in G: continue
                    f=first_sequence(r[i+1:],first)
                    add=(f-{EPS})|(follow[n] if EPS in f else set())
                    if add-follow[s]: follow[s]|=add; changed=True
    table={}; conflicts=[]
    for n,rules in G.items():
        for r in rules:
            f=first_sequence(r,first); look=(f-{EPS})|(follow[n] if EPS in f else set())
            for t in sorted(look):
                key=(n,t)
                if key in table and table[key]!=r: conflicts.append((key,table[key],r))
                table[key]=r
    return first,follow,table,conflicts

if __name__=='__main__':
    first,follow,table,conflicts=audit()
    for n in G: print(f'{n}: FIRST={sorted(first[n])} FOLLOW={sorted(follow[n])}')
    print(f'LL(1) table entries: {len(table)}; conflicts: {len(conflicts)}')
    for c in conflicts: print(c)
    raise SystemExit(bool(conflicts))
