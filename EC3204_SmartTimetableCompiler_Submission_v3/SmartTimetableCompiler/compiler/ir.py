from dataclasses import dataclass
import json
from .type_system import Type,display_value
from .diagnostics import Span, single_line

@dataclass(frozen=True)
class Temp:
    id: int
    type: Type

@dataclass(frozen=True)
class Instruction:
    opcode: str
    result: Temp | None
    operands: tuple
    span: Span
    function: str | None = None

@dataclass(frozen=True)
class MeetingIR:
    section_id: int
    day: int
    start: int
    end: int
    building: str
    metadata: dict
    span: Span

@dataclass(frozen=True)
class SectionIR:
    id: int
    course_id: int
    name: str
    meetings: tuple
    metadata: dict

@dataclass(frozen=True)
class CourseIR:
    id: int
    name: str
    credits: object
    lecture_hours: int
    lab_hours: int
    metadata: dict

@dataclass(frozen=True)
class ScheduleIR:
    courses: dict
    sections: dict
    selections: dict
    travel: dict
    semester: tuple | None

@dataclass(frozen=True)
class ProgramIR:
    schedule: ScheduleIR
    instructions: tuple
    mode: str
    mode_span: Span = Span('<input>')
    static_rejection: Span | None = None


def operand_text(x):
    if isinstance(x,Temp): return f't{x.id}'
    return f'{x.type.value}({json.dumps(display_value(x.value),ensure_ascii=False)})'

def format_ir(ir):
    s=ir.schedule; lines=['STATIC SCHEDULE']
    if s.semester: lines.append(f'SEMESTER {s.semester[0]} {s.semester[1]}')
    for c in s.courses.values():
        lines.append(f'COURSE {c.id} {c.name} CREDIT {display_value(c.credits)} HOURS {c.lecture_hours},{c.lab_hours} '+json.dumps(c.metadata,ensure_ascii=False))
    for sec in s.sections.values():
        lines.append(f'SECTION {sec.id} COURSE {sec.course_id} {sec.name} '+json.dumps(sec.metadata,ensure_ascii=False))
        for m in sec.meetings:
            lines.append(f'MEETING SECTION {sec.id} DAY {m.day} START {m.start} END {m.end} BUILDING {json.dumps(m.building,ensure_ascii=False)} '+json.dumps(m.metadata,ensure_ascii=False))
    for c,opts in s.selections.items(): lines.append(f'SELECT COURSE {c} OPTIONS '+str(list(opts)))
    for pair,d in s.travel.items(): lines.append(f'TRAVEL {pair!r} {d}min')
    lines.append('CONSTRAINT INSTRUCTIONS')
    for i in ir.instructions:
        lhs=f't{i.result.id} = ' if i.result is not None else ''
        operands=', '.join(operand_text(x) for x in i.operands)
        if i.opcode=='CALL': rhs=f'CALL {i.function}({operands})'
        else: rhs=f'{i.opcode} {operands}'
        lines.append(lhs+rhs+f'  ; {i.span.line}:{i.span.column}')
    if ir.static_rejection is not None:
        span = ir.static_rejection
        lines.append(f'STATIC FALSE REQUIRE AT {span.line}:{span.column}')
    lines.append('MODE '+ir.mode)
    return '\n'.join(map(single_line, lines))
