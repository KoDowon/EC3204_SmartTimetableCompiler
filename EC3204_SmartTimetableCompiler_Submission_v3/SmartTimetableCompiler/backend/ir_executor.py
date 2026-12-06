from dataclasses import dataclass,field
from compiler.ir import Temp
from compiler.type_system import Const,calculate,check_numeric_limit
from compiler.diagnostics import CompilerError
from .schedule import time_conflicts
from .builtins import invoke

@dataclass
class ExecutionResult:
    status: str
    violations: list = field(default_factory=list)
    assertions: list = field(default_factory=list)
    objective: Const | None = None
    objective_mode: str | None = None
    error: CompilerError | None = None

class IRExecutor:
    def __init__(self,ir,schedule):
        self.ir=ir; self.schedule=schedule; self.values={}; self.evidence={}
    def resolve(self,x): return self.values[x.id] if isinstance(x,Temp) else x
    def operand_evidence(self, operand):
        return self.evidence.get(operand.id, ()) if isinstance(operand, Temp) else ()

    def execute(self):
        result=ExecutionResult('ACCEPT')
        try:
            # The selected total is both a builtin result and a published schedule field.
            check_numeric_limit(self.schedule.total_credits, self.ir.mode_span, 'RUN001')
            result.violations.extend(time_conflicts(self.schedule))
            if result.violations:
                result.status = 'REJECT'
                return result
            for ins in self.ir.instructions:
                if ins.opcode == 'IF_FEASIBLE':
                    if result.violations:
                        break
                    continue
                args=[self.resolve(x) for x in ins.operands]
                evidence = ()
                if ins.opcode=='CALL':
                    out = invoke(ins.function, args, self.schedule, ins.span)
                    value, evidence = out.value, out.evidence
                elif ins.opcode=='ASSERT':
                    passed=args[0].value; result.assertions.append(passed)
                    if not passed:
                        result.violations.append(f'ConstraintViolation at {ins.span.line}:{ins.span.column}: REQUIRE is FALSE')
                        result.violations.extend(self.operand_evidence(ins.operands[0]))
                    continue
                elif ins.opcode in ('MINIMIZE','MAXIMIZE'):
                    result.objective=args[0]; result.objective_mode=ins.opcode; continue
                else:
                    value = calculate(ins.opcode, args, ins.span, 'RUN001')
                    # A false AND is explained by false children, a true OR by true ones.
                    reasons = []
                    for operand, arg in zip(ins.operands, args):
                        if ins.opcode in ('AND', 'OR') and arg.value != value.value:
                            continue
                        reasons.extend(self.operand_evidence(operand))
                    evidence = tuple(dict.fromkeys(reasons))
                self.values[ins.result.id]=value
                self.evidence[ins.result.id]=evidence
        except CompilerError as e:
            result.status='ERROR'; result.error=e; return result
        if result.violations: result.status='REJECT'
        return result

def execute(ir,schedule): return IRExecutor(ir,schedule).execute()
