# CFG and LL(1) verification

Exact executable CFG: `compiler/grammar.py`. Run `python3 -m compiler.grammar` to display FIRST and FOLLOW sets, the number of predictive table entries, and any conflicts. FIRST and FOLLOW are computed to a fixed point; epsilon productions use FOLLOW for their table entries. Runtime uses predictive recursive descent, not table lookup. Parser robustness limits are additional restrictions; a conflict-free CFG audit is not a formal equivalence proof for the implementation.

```ebnf
program = ["SEMESTER" INTEGER SEMESTER_LITERAL ";"] statement* ("CHECK" | "GENERATE") ";" EOF
statement = course | let | selection | travel | constraints
course = "COURSE" ID "{" course_field* section (course_field | section)* "}"
section = "SECTION" ID "{" section_field* meeting (section_field | meeting)* "}"
meeting = "MEETING" "{" meeting_field* "}"
course_field = ("CODE" | "NAME" | "CATEGORY" | "DEPARTMENT") "=" expr ";" | "CREDIT" "=" "(" expr "," expr "," expr ")" ";"
section_field = ("PROFESSOR" | "CAPACITY" | "ENROLLED" | "LANGUAGE") "=" expr ";"
meeting_field = ("DAY" | "BUILDING" | "ROOM" | "TYPE") "=" expr ";" | "TIME" "=" TIME_LITERAL "-" TIME_LITERAL ";"
let = "LET" ID "=" expr ";"
selection = "TAKE" ID "." ID ";" | ("CHOOSE" | "OPTIONAL") ID ";"
travel = "TRAVEL" "(" STRING "," STRING ")" "=" DURATION ";"
constraints = "CONSTRAINTS" "{" (("REQUIRE" | "MINIMIZE" | "MAXIMIZE") expr ";")+ "}"
expr = or_expr
or_expr = and_expr ("OR" and_expr)*
and_expr = not_expr ("AND" not_expr)*
not_expr = "NOT" not_expr | comparison
comparison = sum [comp_op sum]
comp_op = "==" | "!=" | "<" | "<=" | ">" | ">="
sum = product (("+" | "-") product)*
product = primary (("*" | "/") primary)*
primary = literal | ID ["(" [expr ("," expr)*] ")"] | "(" expr ")"
literal = INTEGER | DECIMAL | STRING | TIME_LITERAL | DURATION | DAY_LITERAL | BOOLEAN | CATEGORY_LITERAL | SEMESTER_LITERAL | MEETING_TYPE_LITERAL
```
