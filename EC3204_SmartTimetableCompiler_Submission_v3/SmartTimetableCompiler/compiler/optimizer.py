from dataclasses import replace
from .ir import Temp
from .type_system import Const,calculate

PURE_OPS={'ADD','SUB','MUL','DIV','EQ','NE','LT','LE','GT','GE','AND','OR','NOT'}
# CALLs can return diagnostic evidence or fail; only these total, pure calls are CSE-safe.
CSE_CALLS={'total_credits','credits','selected','free_day','class_count','first_class','last_class','idle_time','min_gap','no_overlap'}

def optimize(ir):
    aliases={}; seen={}; output=[]
    def resolve(x):
        while isinstance(x,Temp) and x.id in aliases: x=aliases[x.id]
        return x
    for ins in ir.instructions:
        args=tuple(resolve(x) for x in ins.operands)
        if ins.opcode in PURE_OPS and all(isinstance(x,Const) for x in args):
            aliases[ins.result.id]=calculate(ins.opcode,args,ins.span)
            continue
        # Only common expressions guaranteed not to raise or lose diagnostic provenance.
        if ins.opcode=='CALL' and ins.function in CSE_CALLS:
            key=(ins.function,args)
            if key in seen:
                aliases[ins.result.id]=seen[key]; continue
            seen[key]=ins.result
        output.append(replace(ins,operands=args))
    return replace(ir,instructions=tuple(output))
