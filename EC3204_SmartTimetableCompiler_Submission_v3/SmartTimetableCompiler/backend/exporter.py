import json
from fractions import Fraction
from compiler.tokens import DAYS
from compiler.diagnostics import single_line, text_value
from .schedule import clock

def number(v):
    if isinstance(v,Fraction): return v.numerator if v.denominator==1 else str(v)
    return v

def to_dict(result):
    data={'result':result.status,'evaluated':result.evaluated,'pruned':result.pruned,'feasible':result.feasible,'evaluation_errors':result.errors}
    data['search_stop'] = result.search_stop
    if result.sample_error is not None:
        data['sample_evaluation_error'] = result.sample_error
    if result.schedule is None:
        data['reason_scope'] = 'representative'
        data['violations']=list(result.first_rejection); return data
    s=result.schedule; e=result.execution
    data['semester']=s.catalog.semester; data['total_credits']=number(s.total_credits)
    data['selected_sections']=[{'course':s.catalog.courses[s.catalog.sections[i].course_id].name,'section':s.catalog.sections[i].name,
                                'course_metadata':s.catalog.courses[s.catalog.sections[i].course_id].metadata,'section_metadata':s.catalog.sections[i].metadata} for i in s.section_ids]
    data['meetings']=[{'course':s.catalog.courses[s.catalog.sections[m.section_id].course_id].name,'section':s.catalog.sections[m.section_id].name,
                       'day':DAYS[m.day],'start':clock(m.start),'end':clock(m.end),'building':m.building,**m.metadata} for m in s.meetings]
    data['assertions']=e.assertions; data['violations']=e.violations
    if e.objective is not None: data['objective']={'mode':e.objective_mode,'type':e.objective.type.value,'value':number(e.objective.value)}
    return data

def format_result(result,style='text'):
    data=to_dict(result)
    if style=='json': return json.dumps(data,ensure_ascii=False,indent=2)
    lines=[f'Result: {data["result"]}',f'Candidates evaluated: {data["evaluated"]}; branches pruned: {data["pruned"]}; feasible: {data["feasible"]}; evaluation errors: {data["evaluation_errors"]}']
    lines.append(f'Search stop: {data["search_stop"]}')
    if 'sample_evaluation_error' in data:
        lines.append('Sample candidate error: ' + data['sample_evaluation_error'])
    if 'total_credits' in data:
        lines.append(f'Total Credits: {data["total_credits"]}')
        lines.append('Selected Sections:')
        lines.extend(f'  {s["course"]}.{s["section"]}' for s in data['selected_sections'])
        lines.extend(f'  {m["day"]} {m["start"]}-{m["end"]} {m["course"]}.{m["section"]} {text_value(m["building"])}' for m in data['meetings'])
    if 'objective' in data:
        o=data['objective']; lines.append(f'Objective: {o["mode"]} {o["value"]} ({o["type"]})')
    if data.get('reason_scope') == 'representative':
        lines.append('Representative rejection:')
    lines.extend(text_value(item) for item in data['violations'])
    return '\n'.join(map(single_line, lines))
