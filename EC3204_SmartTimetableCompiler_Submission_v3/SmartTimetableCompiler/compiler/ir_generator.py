from . import ast_nodes as A
from .tokens import K
from .type_system import OPCODES
from .ir import Temp,Instruction,MeetingIR,SectionIR,CourseIR,ScheduleIR,ProgramIR

class IRGenerator:
    def __init__(self,checked):
        self.checked=checked; self.instructions=[]; self.temp_counter=0; self.operands={}
    def emit(self,opcode,operands,span,result_type=None,function=None):
        result=None
        if result_type is not None:
            result=Temp(self.temp_counter,result_type); self.temp_counter+=1
        self.instructions.append(Instruction(opcode,result,tuple(operands),span,function))
        return result
    def emit_expr(self,node):
        typ=self.checked.types[node]
        if isinstance(node,A.Literal): return self.checked.constants[node]
        if isinstance(node,A.Name):
            return self.operands.get(node.token.text,self.checked.constants[node])
        if isinstance(node,A.Binary): args=[self.emit_expr(node.left),self.emit_expr(node.right)]
        elif isinstance(node,A.Unary): args=[self.emit_expr(node.operand)]
        elif isinstance(node,A.Call):
            return self.emit('CALL',[self.emit_expr(a) for a in node.arguments],node.span,typ,node.token.text)
        else: raise TypeError(type(node))
        return self.emit(OPCODES[node.operator.kind],args,node.span,typ)
    def static_schedule(self):
        courses={}; sections={}
        def metadata(f,excluded): return {k.name.lower():v for k,v in f.items() if k not in excluded}
        for c in self.checked.symbols.courses.values():
            d=c.declaration; f=self.checked.fields[id(d)]; a,b,credits=f[K.CREDIT]
            courses[c.id]=CourseIR(c.id,d.name.text,credits,a,b,metadata(f,{K.CREDIT}))
            for sec in c.sections.values():
                sd=sec.declaration; sf=self.checked.fields[id(sd)]; meetings=[]
                for m in sd.meetings:
                    mf=self.checked.fields[id(m)]; start,end=mf[K.TIME]
                    meetings.append(MeetingIR(sec.id,mf[K.DAY],start,end,mf[K.BUILDING],metadata(mf,{K.DAY,K.TIME,K.BUILDING}),m.span))
                sections[sec.id]=SectionIR(sec.id,c.id,sd.name.text,tuple(meetings),metadata(sf,set()))
        return ScheduleIR(courses,sections,self.checked.selections,self.checked.travel,self.checked.semester)
    def requirement_may_raise(self, node):
        # Static subexpressions have already been validated by semantic analysis.
        if node in self.checked.constants:
            return False
        if isinstance(node, A.Call):
            if node.token.text == 'free' and any(
                    arg not in self.checked.constants for arg in node.arguments[1:]):
                return True
            return any(self.requirement_may_raise(arg) for arg in node.arguments)
        if isinstance(node, A.Unary):
            return self.requirement_may_raise(node.operand)
        if isinstance(node, A.Binary):
            if node.operator.kind in (K.PLUS, K.MINUS, K.MULTIPLY, K.DIVIDE):
                return True
            return self.requirement_may_raise(node.left) or self.requirement_may_raise(node.right)
        return True

    def lower(self):
        requirements = []
        for d in self.checked.program.statements:
            if isinstance(d,A.Let): self.operands[d.name.text]=self.emit_expr(d.expression)
            elif isinstance(d,A.Constraints):
                for r in d.statements:
                    if isinstance(r, A.Require):
                        self.emit('ASSERT', [self.emit_expr(r.expression)], r.span)
                        requirements.append(r)
        objective = self.checked.objective
        if objective is not None:
            self.emit('IF_FEASIBLE', [], objective.mode.span)
            value = self.emit_expr(objective.expression)
            self.emit(objective.mode.text, [value], objective.mode.span)
        mode = self.checked.program.mode
        static_rejection = None
        constants = self.checked.constants
        if mode.kind == K.GENERATE:
            false_rule = next((r for r in requirements if r.expression in constants
                               and not constants[r.expression].value), None)
            if false_rule and not any(self.requirement_may_raise(r.expression) for r in requirements):
                static_rejection = false_rule.span
        return ProgramIR(self.static_schedule(), tuple(self.instructions), mode.text,
                         mode.span, static_rejection)

def lower(checked): return IRGenerator(checked).lower()
