# EC3204 demo / grading alignment

Based on supplied grading sheet Team 13 and Demo Checklist pp.1–3. Conform 5, Lexer 10, Parser 15, Semantics 20, IR 20, Modularity 10, Testing 8, AI usage 7, Creative 5; bonus up to 10. Robust auto column is not another independent basic score in total formula.

| Time | Demo |
|---|---|
| 0–1 | Introduce examples/base.src |
| 1–2 | ./run.sh --phase lex examples/base.src (kind/text/line/column) |
| 2–4 | ./run.sh --phase parse examples/valid/precedence.src; nested AST in generate.src |
| 4–6 | Open docs/errors.md; three commands below; exit 2 |
| 6–8 | Compare the IR of examples/base.src with and without --no-opt. In `t3 = LE t2, Int(7)`, 7 is folded from `1 + 2 * 3` and t2 is the selected credit total. START 540 represents 09:00. |
| 8–9 | Instructor's new input; prepare for two unseen tests |
| 9–10 | Both team members answer separately about code and AI use |

```sh
./run.sh --phase sema examples/invalid/bad_section.src
./run.sh --phase sema examples/invalid/bad_argument_type.src
./run.sh --phase sema examples/invalid/bad_require_type.src
./run.sh --run examples/valid/generate.src
```

| Phase | Easy | Medium | Error or rejected candidate |
|---|---|---|---|
| lex | `examples/valid/simple_let.src` | `examples/valid/generate.src` | `examples/invalid/malformed_time.src` |
| parse | `examples/valid/simple_let.src` | `examples/valid/precedence.src` | `examples/invalid/missing_semicolon.src` |
| sema | `examples/base.src` | `examples/valid/generate.src` | `examples/invalid/bad_section.src` (all three commands above) |
| ir | `examples/valid/precedence.src` | `examples/base.src` | `examples/invalid/invalid_time.src` |
| runtime bonus | `examples/base.src` | `examples/valid/generate.src` | `examples/valid/travel_reject.src`, `examples/valid/unsat.src` |

The checklist specifies December 6 for the last GitHub push. Both members attend the Zoom demo and explain code in GitHub. Have the terminal, repository and docs open before the demo. Describe any known limitations at the start.
