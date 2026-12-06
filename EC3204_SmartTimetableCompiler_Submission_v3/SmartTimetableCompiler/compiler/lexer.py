import json
from fractions import Fraction
from .diagnostics import Span, CompilerError, single_line
from .tokens import K, Token, WORDS, SINGLE, DOUBLE
from .dfa import (is_digit, is_letter, classify, longest_match, IDENTIFIER_TRANSITIONS,
                  NUMERIC_TRANSITIONS, NUMERIC_ACCEPT)

class Lexer:
    def __init__(self, source, path='<input>'):
        self.source = source.replace('\r\n','\n').replace('\r','\n')
        self.path = path
        self.position = 0
        self.line = self.column = 1
        self.tokens = []

    def span(self):
        return Span(self.path, self.line, self.column)

    def peek(self, offset=0):
        i = self.position + offset
        return self.source[i] if i < len(self.source) else None

    def advance(self):
        c = self.peek()
        if c is not None:
            self.position += 1
            if c == '\n':
                self.line += 1
                self.column = 1
            else:
                self.column += 1
        return c

    def consume_to(self, end):
        while self.position < end:
            self.advance()

    def emit(self, kind, start, span, value=None):
        self.tokens.append(Token(kind,self.source[start:self.position],value,span))

    def scan_identifier(self):
        start, span = self.position, self.span()
        last, _, _ = longest_match(self.source,start,IDENTIFIER_TRANSITIONS,{'ID':K.IDENTIFIER},
                                    lambda c: 'letter' if is_letter(c) else 'digit' if is_digit(c) else c)
        end, _ = last
        self.consume_to(end)
        text = self.source[start:end]
        kind, value = WORDS.get(text,(K.IDENTIFIER,text))
        self.emit(kind,start,span,value)

    def scan_number(self):
        start, span = self.position, self.span()
        last, state, cursor = longest_match(self.source,start,NUMERIC_TRANSITIONS,NUMERIC_ACCEPT,classify)
        end, kind = last
        following = self.source[end:end+1]
        # A colon/letter/dot suffix commits to a numeric literal, not another token.
        if cursor != end or (following and (is_letter(following) or is_digit(following) or following in ':.')):
            raise CompilerError('LEX004','malformed numeric/time/duration literal',span)
        text = self.source[start:end]
        if len(text) > 128:
            raise CompilerError('LEX005','numeric literal exceeds 128 characters',span)
        if kind == K.TIME_LITERAL:
            value = tuple(map(int,text.split(':')))
        elif kind == K.DURATION:
            value = int(text[:-3])
        elif kind == K.DECIMAL:
            value = Fraction(text)
        else:
            value = int(text)
        self.consume_to(end)
        self.emit(kind,start,span,value)

    def scan_string(self):
        start, span = self.position, self.span()
        self.advance()
        value = []
        escapes = {'"':'"','\\':'\\','n':'\n','r':'\r','t':'\t'}
        while True:
            c = self.advance()
            if c is None or c == '\n':
                raise CompilerError('LEX002','unterminated string',span)
            if c == '"':
                break
            if c == '\\':
                c = self.advance()
                if c not in escapes:
                    raise CompilerError('LEX002','invalid or unterminated string escape',span)
                c = escapes[c]
            value.append(c)
        self.emit(K.STRING,start,span,''.join(value))

    def skip_comment(self):
        span = self.span()
        if self.source.startswith('//',self.position):
            while self.peek() not in (None,'\n'):
                self.advance()
        else:
            self.advance(); self.advance()
            while not self.source.startswith('*/',self.position):
                if self.peek() is None:
                    raise CompilerError('LEX003','unterminated block comment',span)
                self.advance()
            self.advance(); self.advance()

    def tokenize(self):
        while (c := self.peek()) is not None:
            start, span = self.position,self.span()
            if c in ' \t\n':
                self.advance()
            elif self.source.startswith(('//','/*'),start):
                self.skip_comment()
            elif is_letter(c):
                self.scan_identifier()
            elif is_digit(c):
                self.scan_number()
            elif c == '"':
                self.scan_string()
            elif (pair := self.source[start:start+2]) in DOUBLE:
                self.consume_to(start+2)
                self.emit(DOUBLE[pair],start,span)
            elif c in SINGLE:
                self.advance()
                self.emit(SINGLE[c],start,span)
            else:
                raise CompilerError('LEX001',f'unexpected character {c!r}',span)
        self.tokens.append(Token(K.EOF,'',None,self.span()))
        return self.tokens

def tokenize(source,path='<input>'):
    return Lexer(source,path).tokenize()

def format_tokens(tokens):
    rows = []
    for token in tokens:
        spelling = single_line(json.dumps(token.text, ensure_ascii=False))
        rows.append(f'{token.kind.name:<22} {spelling}\t{token.span.line}\t{token.span.column}')
    return '\n'.join(rows)
