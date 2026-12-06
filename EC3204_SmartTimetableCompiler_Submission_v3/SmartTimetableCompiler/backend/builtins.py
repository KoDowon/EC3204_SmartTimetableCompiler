from dataclasses import dataclass
from compiler.diagnostics import CompilerError
from compiler.type_system import SIGNATURES,Const
from .schedule import time_conflicts,travel_violations,room_violations,gaps

@dataclass(frozen=True)
class BuiltinResult:
    value: Const
    evidence: tuple = ()

def invoke(name,args,schedule,span):
    """Read-only domain functions. Evidence never rejects a candidate by itself."""
    values=[a.value for a in args]; evidence=[]; cat=schedule.catalog
    if name=='total_credits': v=schedule.total_credits
    elif name=='credits': v=cat.courses[values[0]].credits
    elif name=='selected': v=values[0] in schedule.course_ids
    elif name=='free_day': v=not schedule.by_day[values[0]]
    elif name=='free':
        day,start,end=values
        if start>=end: raise CompilerError('RUN001','free() requires start < end',span)
        v=not any(m.start<end and start<m.end for m in schedule.by_day[day])
    elif name=='first_class': v=min((m.start for m in schedule.by_day[values[0]]),default=1440)
    elif name=='last_class': v=max((m.end for m in schedule.by_day[values[0]]),default=0)
    elif name=='class_count': v=len(schedule.by_day[values[0]])
    elif name=='idle_time': v=sum(max(0,g) for g in gaps(schedule))
    elif name=='min_gap': v=min(gaps(schedule),default=1440)
    elif name=='no_overlap': evidence=time_conflicts(schedule); v=not evidence
    elif name=='travel_ok': evidence=travel_violations(schedule); v=not evidence
    elif name=='no_room_conflict': evidence=room_violations(cat,schedule.meetings); v=not evidence
    elif name=='catalog_rooms_ok': evidence=room_violations(cat,[m for s in cat.sections.values() for m in s.meetings]); v=not evidence
    elif name=='seats_available':
        for sid in schedule.section_ids:
            s=cat.sections[sid]; meta=s.metadata
            if 'capacity' not in meta or 'enrolled' not in meta: evidence.append(f'MissingSeatInformation: {cat.courses[s.course_id].name}.{s.name}')
            elif meta['enrolled']>=meta['capacity']: evidence.append(f'NoSeatsAvailable: {cat.courses[s.course_id].name}.{s.name}')
        v=not evidence
    else: raise ValueError(f'unknown IR function {name}')
    return BuiltinResult(Const(SIGNATURES[name][1],v),tuple(evidence))
