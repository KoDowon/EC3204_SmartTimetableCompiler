"""Explicit deterministic transition tables; no regex scanner dependency."""
from .tokens import K

def is_digit(c):
    return c is not None and '0' <= c <= '9'

def is_letter(c):
    return c is not None and ('a' <= c <= 'z' or 'A' <= c <= 'Z' or c == '_')

def classify(c):
    return 'digit' if is_digit(c) else c

IDENTIFIER_TRANSITIONS = {('START','letter'):'ID', ('ID','letter'):'ID', ('ID','digit'):'ID'}
NUMERIC_TRANSITIONS = {
    ('START','digit'):'N1', ('N1','digit'):'N2', ('N2','digit'):'N3', ('N3','digit'):'N3',
    ('N2',':'):'T0', ('T0','digit'):'T1', ('T1','digit'):'T2',
    ('D1','i'):'D2', ('D2','n'):'D3', ('DOT','digit'):'F', ('F','digit'):'F',
}
for state in ('N1','N2','N3'):
    NUMERIC_TRANSITIONS[state,'m'] = 'D1'
    NUMERIC_TRANSITIONS[state,'.'] = 'DOT'
NUMERIC_ACCEPT = {'N1':K.INTEGER,'N2':K.INTEGER,'N3':K.INTEGER,'T2':K.TIME_LITERAL,'D3':K.DURATION,'F':K.DECIMAL}

def longest_match(source, start, transitions, accepting, classifier):
    """Return last accepting (end, kind), final state and examined end."""
    state, cursor, last = 'START', start, None
    while cursor < len(source):
        next_state = transitions.get((state, classifier(source[cursor])))
        if next_state is None:
            break
        state = next_state
        cursor += 1
        if state in accepting:
            last = (cursor, accepting[state])
    return last, state, cursor
