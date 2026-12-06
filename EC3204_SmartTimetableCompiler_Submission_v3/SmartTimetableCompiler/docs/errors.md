# Error catalog

One-line diagnostic `path:line:column: error[CODE]: message`, exit 2. Reproducers in examples/invalid/ or CLI tests. Runtime constraint violations are completed candidate rejections, not compiler errors.

| Code | Meaning | Reproducer (.src unless noted) |
|---|---|---|
| IN001 | Source read/UTF-8 failure | missing path or invalid UTF-8 (CLI test) |
| IN002 | Empty source | empty |
| LEX001 | Unexpected character | invalid_character |
| LEX002 | Invalid or unclosed string | unclosed_string |
| LEX003 | Unclosed block comment | unclosed_comment |
| LEX004 | Malformed numeric literal | malformed_time |
| LEX005 | Numeric literal too long | huge_literal |
| SYN001 | Required token missing | missing_semicolon |
| SYN002 | Unexpected grammatical construct | bad_statement |
| SYN003 | Expression size/depth limit | too_deep |
| SEM001 | Unknown course | bad_course |
| SEM002 | Unknown section | bad_section |
| SEM003 | Wrong argument type | bad_argument_type |
| SEM004 | REQUIRE not Boolean | bad_require_type |
| SEM005 | Duplicate or reserved declaration/code | duplicate_course |
| SEM006 | Invalid clock literal | invalid_time |
| SEM007 | Invalid time range | invalid_range |
| SEM008 | Invalid operand types | bad_operator |
| SEM009 | Unknown name | unknown_name |
| SEM010 | Missing required field | missing_field |
| SEM011 | Duplicate field | duplicate_field |
| SEM012 | Unknown function | unknown_function |
| SEM013 | Wrong argument count | wrong_arity |
| SEM014 | Duplicate course selection | double_take |
| SEM015 | Dynamic LET | dynamic_let |
| SEM016 | Static arithmetic error | divide_zero |
| SEM017 | Invalid field type or nonconstant field | bad_field_type |
| SEM018 | Invalid field value or identifier string | bad_field_value |
| SEM019 | Selection incompatible with CHECK | bad_mode |
| SEM020 | Invalid/duplicate travel declaration or endpoint label | duplicate_travel |
| SEM021 | Invalid objective | bad_objective |
| RUN001 | Runtime arithmetic/function evaluation error | runtime_divide_zero (use --run) |
