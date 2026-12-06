#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path
from compiler.diagnostics import CompilerError,Span
from compiler.lexer import tokenize,format_tokens
from compiler.tokens import K
from compiler.parser import parse
from compiler.ast_printer import format_ast
from compiler.semantic import analyze,format_sema
from compiler.ir_generator import lower
from compiler.ir import format_ir
from compiler.optimizer import optimize
from backend.solver import solve
from backend.exporter import format_result


def read_source(path):
    try:
        raw = Path(path).read_bytes()
    except OSError as error:
        raise CompilerError('IN001', f'cannot read source: {error}', Span(path)) from None
    data = raw.removeprefix(b'\xef\xbb\xbf')
    try:
        return data.decode('utf-8')
    except UnicodeDecodeError as error:
        prefix = data[:error.start].decode('utf-8').replace('\r\n', '\n').replace('\r', '\n')
        line = prefix.count('\n') + 1
        column = len(prefix.rpartition('\n')[2]) + 1
        raise CompilerError('IN001', f'invalid UTF-8: {error.reason}', Span(path, line, column)) from None


def main(argv=None):
    p=argparse.ArgumentParser(description='Smart Timetable Compiler')
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--phase',choices=['lex','parse','sema','ir']); g.add_argument('--run',action='store_true')
    p.add_argument('--no-opt',action='store_true',help='show/run unoptimized IR')
    p.add_argument('--format', choices=['text', 'json'], help='output format for --run')
    p.add_argument('source'); args=p.parse_args(argv)
    if args.format is not None and not args.run:
        p.error('--format requires --run')
    if args.no_opt and not (args.run or args.phase == 'ir'):
        p.error('--no-opt requires --phase ir or --run')
    try:
        source = read_source(args.source)
        tokens=tokenize(source,args.source)
        if tokens[0].kind==K.EOF: raise CompilerError('IN002','empty program',tokens[0].span)
        if args.phase=='lex': output=format_tokens(tokens)
        else:
            ast=parse(tokens)
            if args.phase=='parse': output=format_ast(ast)
            else:
                checked=analyze(ast)
                if args.phase=='sema': output=format_sema(checked)
                else:
                    ir=lower(checked)
                    if not args.no_opt: ir=optimize(ir)
                    output=format_result(solve(ir),args.format or 'text') if args.run else format_ir(ir)
        print(output); return 0
    except CompilerError as e:
        print(e, file=sys.stderr); return 2
    except Exception as e:
        # Internal failure must not masquerade as a source error.
        print(f'internal compiler error: {type(e).__name__}: {e}',file=sys.stderr); return 1

if __name__ == '__main__':
    # Use a consistent encoding for terminal output and redirected output.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    sys.exit(main())
