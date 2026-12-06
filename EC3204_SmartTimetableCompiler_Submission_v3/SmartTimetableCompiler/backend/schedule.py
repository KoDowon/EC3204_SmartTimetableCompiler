from dataclasses import dataclass
from fractions import Fraction
from itertools import islice
from compiler.tokens import DAYS

@dataclass
class Schedule:
    catalog: object
    section_ids: tuple
    course_ids: frozenset
    total_credits: Fraction
    by_day: dict

    @property
    def meetings(self): return [m for day in self.by_day.values() for m in day]

def build_schedule(catalog,section_ids):
    ids=tuple(s for s in section_ids if s is not None)
    courses=frozenset(catalog.sections[s].course_id for s in ids)
    by_day={i:[] for i in range(7)}
    for s in ids:
        for m in catalog.sections[s].meetings: by_day[m.day].append(m)
    for ms in by_day.values(): ms.sort(key=lambda m:(m.start,m.end,m.section_id))
    return Schedule(catalog,ids,courses,sum((Fraction(catalog.courses[c].credits) for c in courses),Fraction(0)),by_day)

def clock(m): return f'{m//60:02}:{m%60:02}'

def label(catalog,m):
    s=catalog.sections[m.section_id]; c=catalog.courses[s.course_id]
    return f'{c.name}.{s.name} {DAYS[m.day]} {clock(m.start)}-{clock(m.end)}'

def overlapping_pairs(meetings):
    # Ordered by start. Once b starts at/after a.end, every later b is disjoint.
    for index, a in enumerate(meetings):
        for j in range(index + 1, len(meetings)):
            b = meetings[j]
            if b.start >= a.end:
                break
            yield a, b


def has_time_conflict(schedule):
    return any(b.start < a.end for meetings in schedule.by_day.values()
               for a, b in zip(meetings, meetings[1:]))


def diagnostic_sample(messages):
    limit = 20
    sample = list(islice(messages, limit + 1))
    if len(sample) > limit:
        sample[-1] = f'Additional violations omitted (showing first {limit})'
    return sample


def time_conflicts(schedule):
    return diagnostic_sample(
        f'TimeConflict: {label(schedule.catalog,a)} / {label(schedule.catalog,b)}; '
        f'overlap {clock(max(a.start,b.start))}-{clock(min(a.end,b.end))}'
        for meetings in schedule.by_day.values() for a, b in overlapping_pairs(meetings)
    )

def gaps(schedule):
    return [b.start-a.end for ms in schedule.by_day.values() for a,b in zip(ms,ms[1:])]

def travel_violations(schedule):
    result=[]
    for ms in schedule.by_day.values():
        for a,b in zip(ms,ms[1:]):
            gap=b.start-a.end
            if gap<0:
                result.append(f'TimeConflict: {label(schedule.catalog,a)} / {label(schedule.catalog,b)}'); continue
            key=tuple(sorted((a.building,b.building)))
            needed=0 if a.building==b.building else schedule.catalog.travel.get(key)
            if needed is None:
                result.append(f'MissingTravelInformation: {a.building} -> {b.building}')
            elif gap<needed:
                result.append(f'TravelTimeInsufficient: {label(schedule.catalog,a)} -> {label(schedule.catalog,b)}; gap {gap}min, required {needed}min')
    return result

def room_violations(catalog,meetings):
    return diagnostic_sample(room_problems(catalog, meetings))


def room_problems(catalog, meetings):
    groups = {}
    for m in meetings:
        room=m.metadata.get('room')
        if room is None:
            yield f'MissingRoomInformation: {label(catalog,m)}'
            continue
        groups.setdefault((m.day,m.building,room),[]).append(m)
    for key,ms in groups.items():
        ms.sort(key=lambda m: (m.start, m.end, m.section_id))
        for a,b in overlapping_pairs(ms):
            yield f'RoomConflict: {key[1]}/{key[2]}: {label(catalog,a)} / {label(catalog,b)}'
