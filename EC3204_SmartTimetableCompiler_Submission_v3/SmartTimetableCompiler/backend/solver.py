from dataclasses import dataclass
from fractions import Fraction
from math import lcm
from compiler.type_system import NUMERIC_BIT_LIMIT
from .schedule import build_schedule,has_time_conflict,time_conflicts
from .ir_executor import execute
from compiler.diagnostics import CompilerError

@dataclass
class SolveResult:
    status: str
    schedule: object = None
    execution: object = None
    evaluated: int = 0
    pruned: int = 0
    feasible: int = 0
    errors: int = 0
    first_rejection: tuple = ()
    search_stop: str = 'fixed'
    sample_error: str | None = None

def credit_totals_fit(catalog):
    """Bound every subset using the common denominator of all selectable courses."""
    denominator, numerator = 1, 0
    for course_id in catalog.selections:
        credit = Fraction(catalog.courses[course_id].credits)
        common = lcm(denominator, credit.denominator)
        if common.bit_length() > NUMERIC_BIT_LIMIT:
            return False
        # Credits are nonnegative, so every subset numerator is at most this sum.
        numerator = numerator * (common // denominator) + credit.numerator * (common // credit.denominator)
        if numerator.bit_length() > NUMERIC_BIT_LIMIT:
            return False
        denominator = common
    return True


def maximum_credit_bound(ir):
    """An unconditional direct MAXIMIZE total_credits() is bounded by the catalog sum."""
    if any(ins.opcode == 'ASSERT' for ins in ir.instructions) or len(ir.instructions) < 2:
        return None
    call, objective = ir.instructions[-2:]
    if (call.opcode == 'CALL' and call.function == 'total_credits'
            and objective.opcode == 'MAXIMIZE' and objective.operands == (call.result,)):
        return sum(ir.schedule.courses[c].credits for c in ir.schedule.selections)
    return None


def solve(ir):
    """Search section choices after checking for a compile-time contradiction."""
    if ir.mode=='CHECK':
        schedule=build_schedule(ir.schedule,[v[0] for v in ir.schedule.selections.values()])
        out=execute(ir,schedule)
        if out.error: raise out.error
        return SolveResult(out.status,schedule,out,1,0,int(out.status=='ACCEPT'))
    can_prune = credit_totals_fit(ir.schedule)
    if can_prune and ir.static_rejection is not None:
        span = ir.static_rejection
        reason = f'ConstraintViolation at {span.line}:{span.column}: REQUIRE is FALSE'
        return SolveResult('UNSAT', pruned=1, first_rejection=(reason,), search_stop='static_infeasible')
    options=list(ir.schedule.selections.values()); result=SolveResult('UNSAT', search_stop='exhausted'); selected=[]
    credit_bound = maximum_credit_bound(ir) if can_prune else None
    first_error=None; has_objective=any(i.opcode in ('MINIMIZE','MAXIMIZE') for i in ir.instructions)
    # Iterative DFS avoids Python recursion limits for many declarations.
    stack=[iter(options[0])] if options else []
    def evaluate():
        nonlocal first_error
        candidate=build_schedule(ir.schedule,selected); out=execute(ir,candidate); result.evaluated+=1
        if out.error:
            result.errors+=1
            if first_error is None:
                first_error = out.error
                result.sample_error = str(out.error)
            return
        if out.status!='ACCEPT':
            if not result.first_rejection: result.first_rejection=tuple(out.violations)
            return
        result.feasible+=1
        better=result.schedule is None
        if not better and has_objective:
            old=result.execution.objective.value; new=out.objective.value
            better=new<old if out.objective_mode=='MINIMIZE' else new>old
        if better: result.schedule=candidate; result.execution=out; result.status='ACCEPT'
    if not options: evaluate()
    while stack:
        try: sid=next(stack[-1])
        except StopIteration:
            stack.pop()
            if selected: selected.pop()
            continue
        selected.append(sid)
        partial = build_schedule(ir.schedule, selected) if can_prune else None
        if partial is not None and has_time_conflict(partial):
            result.pruned+=1
            if not result.first_rejection:
                result.first_rejection = tuple(time_conflicts(partial))
            selected.pop(); continue
        if len(selected)==len(options):
            evaluate(); selected.pop()
            if result.status == 'ACCEPT':
                if not has_objective:
                    result.search_stop = 'first_feasible'
                    break
                if credit_bound is not None and result.execution.objective.value == credit_bound:
                    result.search_stop = 'objective_bound'
                    break
        else: stack.append(iter(options[len(selected)]))
    if result.schedule is None and first_error is not None:
        # Cannot claim infeasibility when some candidate evaluations failed.
        raise CompilerError('RUN001',f'no accepted candidate; {result.errors} candidate evaluation(s) failed: {first_error.message}',first_error.span)
    return result
