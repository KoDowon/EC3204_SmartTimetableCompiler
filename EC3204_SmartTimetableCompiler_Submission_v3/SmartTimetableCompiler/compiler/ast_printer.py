from dataclasses import fields, is_dataclass
from .tokens import Token
from .diagnostics import Span, single_line
from . import ast_nodes as A

def expression_text(node):
    if isinstance(node,A.Literal): return node.token.text
    if isinstance(node,A.Name): return node.token.text
    if isinstance(node,A.Call): return '('+node.token.text+''.join(' '+expression_text(a) for a in node.arguments)+')'
    if isinstance(node,A.Binary): return f'({node.operator.text} {expression_text(node.left)} {expression_text(node.right)})'
    if isinstance(node,A.Unary): return f'({node.operator.text} {expression_text(node.operand)})'
    raise TypeError(type(node))

def format_ast(program):
    lines=[]
    def visit(node,depth=0,label=''):
        prefix='  '*depth+label
        if isinstance(node,(A.Literal,A.Name,A.Call,A.Binary,A.Unary)):
            lines.append(prefix+expression_text(node))
        elif isinstance(node,Token): lines.append(prefix+node.text)
        elif isinstance(node,list):
            if not node: lines.append(prefix+'[]')
            else:
                if label: lines.append(prefix.rstrip())
                for item in node: visit(item,depth+bool(label))
        elif is_dataclass(node):
            lines.append(prefix+type(node).__name__)
            for f in fields(node):
                v=getattr(node,f.name)
                if not isinstance(v,Span) and v is not None: visit(v,depth+1,f.name+': ')
        else: lines.append(prefix+str(node))
    visit(program)
    return '\n'.join(map(single_line, lines))
