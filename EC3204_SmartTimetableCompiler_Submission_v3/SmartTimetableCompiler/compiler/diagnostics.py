from dataclasses import dataclass
import json


def single_line(text):
    """Escape control characters in one output record, preserving readable Unicode."""
    if text.isprintable():
        return text
    return ''.join(ch if ch.isprintable() else json.dumps(ch)[1:-1] for ch in text)


def text_value(value):
    """Display a raw string so a literal backslash differs from an escaped control."""
    return single_line(value.replace('\\', '\\\\'))


@dataclass(frozen=True)
class Span:
    path: str
    line: int = 1
    column: int = 1

class CompilerError(Exception):
    def __init__(self, code, message, span):
        super().__init__(message)
        self.code, self.message, self.span = code, message, span

    def __str__(self):
        s = self.span
        return single_line(f'{s.path}:{s.line}:{s.column}: error[{self.code}]: {self.message}')
