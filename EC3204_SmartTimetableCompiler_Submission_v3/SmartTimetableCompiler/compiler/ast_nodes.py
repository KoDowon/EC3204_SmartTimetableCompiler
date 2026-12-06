from dataclasses import dataclass
from .diagnostics import Span
from .tokens import Token

@dataclass(eq=False)
class Literal:
    token: Token
    @property
    def span(self): return self.token.span

@dataclass(eq=False)
class Name:
    token: Token
    @property
    def span(self): return self.token.span

@dataclass(eq=False)
class Call:
    token: Token
    arguments: list
    @property
    def span(self): return self.token.span

@dataclass(eq=False)
class Binary:
    operator: Token
    left: object
    right: object
    @property
    def span(self): return self.operator.span

@dataclass(eq=False)
class Unary:
    operator: Token
    operand: object
    @property
    def span(self): return self.operator.span

@dataclass
class TimeRange:
    start: Literal
    end: Literal

@dataclass
class Field:
    token: Token
    value: object

@dataclass
class Meeting:
    span: Span
    fields: list

@dataclass
class Section:
    name: Token
    fields: list
    meetings: list

@dataclass
class Course:
    name: Token
    fields: list
    sections: list

@dataclass
class Let:
    name: Token
    expression: object

@dataclass
class Selection:
    mode: Token
    course: Token
    section: Token | None

@dataclass
class Travel:
    span: Span
    source: Literal
    target: Literal
    duration: Literal

@dataclass
class Require:
    span: Span
    expression: object

@dataclass
class Objective:
    mode: Token
    expression: object

@dataclass
class Constraints:
    span: Span
    statements: list

@dataclass
class Semester:
    year: Literal
    term: Literal

@dataclass
class Program:
    statements: list
    mode: Token
