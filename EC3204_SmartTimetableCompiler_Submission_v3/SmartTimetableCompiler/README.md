# EC3204 Team 13 — Smart Timetable Compiler

Python 3.10+ (Linux, macOS, WSL). No third-party dependencies; all example section data are illustrative, not verified GIST registration data.

## Run
```sh
chmod +x run.sh
./run.sh --phase lex examples/base.src
./run.sh --phase parse examples/base.src
./run.sh --phase sema examples/base.src
./run.sh --phase ir examples/base.src
./run.sh --phase ir examples/base.src --no-opt
./run.sh --run examples/valid/generate.src
./run.sh --run examples/valid/generate.src --format json
python3 -m compiler.grammar
python3 -m unittest discover -s tests -v
```
Windows without WSL: use `python main.py` instead of `./run.sh`. Arbitrary input filenames accepted. Exit 0 = completed phase; 2 = source/runtime expression error, one diagnostic on stderr; 1 = internal failure. Runtime ACCEPT/REJECT/UNSAT are completed evaluations (0). IR phase does not execute scheduling constraints.

Use `--format text|json` with `--run`. Use `--no-opt` with `--phase ir` or `--run`. Inapplicable flags produce CLI usage and exit 2. On POSIX, if extraction drops the execute bit, run `chmod +x run.sh` from the project directory.

## Modules
| File | Responsibility |
|---|---|
| main.py, run.sh | CLI, phase dispatch, error/exit handling |
| compiler/diagnostics.py | Span, CompilerError |
| compiler/tokens.py | TokenKind, token and keyword tables |
| compiler/dfa.py, lexer.py | Explicit DFA transitions, maximal munch, scanner, token locations |
| compiler/parser.py, grammar.py | Predictive recursive descent, CFG and FIRST/FOLLOW table audit |
| compiler/ast_nodes.py, ast_printer.py | AST structures and deterministic tree output |
| compiler/symbol_table.py | Global names, nested section scopes |
| compiler/type_system.py | Type rules, typed constants, shared arithmetic, built-in signatures |
| compiler/semantic.py | Declaration collection, resolution, type/range/field validation |
| compiler/ir.py, ir_generator.py | Typed TAC and normalized schedule records |
| compiler/optimizer.py | Constant folding, propagation, conservative CSE |
| backend/schedule.py | Schedule construction, overlap, room and travel checking |
| backend/builtins.py | Runtime function implementations |
| backend/ir_executor.py | TAC interpreter, ASSERT and objective evaluation |
| backend/solver.py | CHECK and DFS generation with conflict pruning |
| backend/exporter.py | Text and JSON output |
| tests/ | Unit and CLI regression tests |
| docs/ | Language specification, grammar, errors, demo, AI usage, test report |

In `generate.src`, Compiler.A02 and Networks.A01 earn 6 credits with 110 minutes of weekly idle time. In `travel_reject.src`, the A01 selection leaves 5 minutes for a 15-minute trip. See docs/language_spec.md for the full scheduling rules.

Demo commands and expected results are in [docs/demo.md](docs/demo.md).
