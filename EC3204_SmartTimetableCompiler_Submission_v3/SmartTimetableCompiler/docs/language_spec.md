# STL 1.0 — Language specification

UTF-8. Keywords case sensitive; identifiers ASCII `[A-Za-z_][A-Za-z0-9_]*`; strings support Unicode and escapes `\"`, `\\`, `\n`, `\r`, `\t`. CRLF/CR normalized to LF; columns count codepoints (tabs count one). `//` and nonnested `/* */` comments. Integer `[0-9]+`, decimal `[0-9]+\.[0-9]+`, time `[0-9]{2}:[0-9]{2}`, duration `[0-9]+min`. Malformed numeric suffixes (e.g. 09:xx, 15minx) rejected, not split; 25:90 recognized lexically, rejected semantically. Numeric literal length is limited to 128 characters. See tokens.py for full keyword/literal map.

Optional `SEMESTER 2026 FALL;` at start (SPRING/FALL, year 1–9999). Last statement CHECK or GENERATE. Statements may be ordered freely except LET constants must be defined before use. Course/section names resolve forward via two-pass analysis.

| Block | Fields | Required |
|---|---|---|
| COURSE ID | CODE String, NAME String, CATEGORY Category, DEPARTMENT String, CREDIT (Int,Int,Number), SECTION blocks | CREDIT, ≥1 SECTION |
| SECTION ID | PROFESSOR String, CAPACITY Int, ENROLLED Int, LANGUAGE String, MEETING blocks | ≥1 MEETING |
| MEETING | DAY Day, TIME clock-clock, BUILDING String, ROOM String, TYPE MeetingType | DAY, TIME, BUILDING |

Fields use `FIELD = value;`, arbitrary order, no duplicates. Except TIME (two literals), field values are compile-time expressions. CREDIT = lecture hours, lab hours, earned credits; nonnegative; third can be fractional. CODE, BUILDING, ROOM and both TRAVEL endpoints are case-sensitive string keys. They must be nonempty and cannot have leading/trailing whitespace, U+200B or U+FEFF. Internal spaces are preserved. These checks apply after constant evaluation. Display names such as NAME and PROFESSOR keep their original text. Course CODE unique if supplied. Enrollment/capacity nonnegative; overbooking allowed in catalog but seats_available returns false. Category and MeetingType enums in tokens.py are DSL-defined, not claimed official GIST classifications.

TRAVEL ("C2", "C3") = 15min; symmetric, one declaration per pair. Same building 0, nonzero self-pair invalid. Missing cross-building data not assumed zero. LET defines immutable constant; no runtime calls. Course names and constants share global scope, built-in names reserved; section names scoped to course. TAKE fixes section; CHOOSE exactly one; OPTIONAL zero or one. CHECK accepts TAKE only; GENERATE accepts all. One selection per course. COURSE alone does not enroll. Empty selection permitted; blank/comment-only source is invalid at CLI. CHECK; is a valid empty schedule. CONSTRAINTS nonempty; all REQUIREs must be Bool and true. Multiple blocks allowed; one MINIMIZE/MAXIMIZE numeric or Duration objective only with GENERATE.

## Types and operators
Int, Decimal, Bool, String, Day, Time, Duration, Course, Category, Semester, MeetingType. Decimal uses exact Fraction arithmetic; mixed numeric promotes Decimal. Integer division floors, decimal division exact. Division by zero SEM016 if known statically, RUN001 otherwise. Numeric/duration results limited to 4096-bit numerator/denominator. No unary +/-; write 0-2. Time+Duration and Duration+Time return Time; Time−Duration returns Time; Time−Time returns signed Duration; Duration±Duration returns Duration. Literal times 00:00–23:59; computed times 00:00–24:00 (24:00 internal sentinel). Equality same type or mixed numeric; ordered comparisons numeric, Time or Duration. NOT, AND, OR require Bool. Eager logical evaluation, not short-circuit. Precedence: primary, multiply/divide, add/subtract, single comparison, NOT, AND, OR. Binary chains left associative; NOT right associative; no chained comparisons. Max 128 expression AST nodes, 32 nesting levels including outer expression, 32 consecutive NOTs.

## Built-ins
| Function | Signature | Meaning |
|---|---|---|
| total_credits | () → Decimal | selected course credit sum once per course |
| credits | (Course) → Decimal | catalog credits regardless of selection |
| free_day | (Day) → Bool | no meetings that day |
| free | (Day,Time,Time) → Bool | no overlap with half-open window, start < end |
| first_class | (Day) → Time | earliest start; 24:00 if none |
| last_class | (Day) → Time | latest end; 00:00 if none |
| class_count | (Day) → Int | meeting count |
| selected | (Course) → Bool | course selected |
| idle_time | () → Duration | same-day sum of gaps |
| min_gap | () → Duration | minimum same-day gap, 1440min if no pair |
| no_overlap | () → Bool | no selected time overlap |
| no_room_conflict | () → Bool | selected room/time conflict absent, missing room returns false |
| catalog_rooms_ok | () → Bool | entire catalog room/time conflict absent, missing room returns false |
| travel_ok | () → Bool | sufficient travel, missing info returns false |
| seats_available | () → Bool | selected enrollment < capacity, missing info returns false |

Weekly half-open intervals. Time overlap mandatory; travel/rooms/seats are checked only if requested. Room identity = building + room; catalog check includes unselected sections; cross-list/shared-class exceptions not modeled. Evidence from false built-ins is reported only when enclosing ASSERT fails. A true OR does not reject because a subcall is false.

The IR uses deterministic IDs, days 0–6, times in minutes and typed three-address instructions. The optimizer folds constants and reuses safe calls. CHECK evaluates one fixed candidate. When a REQUIRE is statically false, GENERATE can report UNSAT immediately if the other requirements are free of candidate-dependent evaluation errors and all selectable credit totals are provably in range. This counts as one pruned search root and zero evaluated candidates. If a requirement can raise a candidate-dependent error, the solver evaluates candidates to preserve eager diagnostics. The search prunes overlapping sections when all possible credit totals are provably in range. Otherwise it checks complete candidates in the same order as CHECK: credit range first, then overlap. With an objective it keeps the first candidate on a tie. For an unconditional direct MAXIMIZE total_credits(), reaching the proven sum of all selectable credits ends the search. Other objectives use exhaustive comparison after overlap pruning. Without an objective it stops at the first feasible candidate. If no candidate is accepted and some evaluations failed, it reports RUN001. Worst-case search is exponential.

Each fully evaluated candidate must have a credit total whose reduced numerator and denominator fit the 4096-bit numeric limit. A violation reports RUN001 at CHECK or GENERATE. JSON represents nonintegral credits as exact fraction strings. Failed assertions include facts from operands that contributed to the Boolean result.

The reader accepts an optional leading UTF-8 BOM. Human-readable output escapes embedded line breaks and control characters. JSON preserves the original string values. For GENERATE, all requirements are evaluated before the objective regardless of declaration order. IF_FEASIBLE skips objective instructions for rejected candidates. Static diagnostics still apply to the entire program.


### Interpreting results

- `evaluated` counts complete candidates executed. `feasible` counts accepted candidates among those visited. `pruned` counts skipped branches (a branch can represent many combinations). `evaluation_errors` counts failed candidate evaluations among visited candidates.
- `search_stop` is `fixed` for CHECK, `first_feasible` for GENERATE stopping at the first solution, `objective_bound` for a proven maximum, `static_infeasible` for a compile-time contradiction that avoids search, or `exhausted` for a completed search.
- ACCEPT with candidate errors includes one `sample_evaluation_error`. The objective compares evaluable feasible candidates. When none is accepted and a candidate evaluation failed, execution reports RUN001. UNSAT diagnostics use `reason_scope: representative` and give one branch or static contradiction as an example.
- A time-conflict check or room predicate reports up to 20 individual details and an omission message if more exist. Time overlap is mandatory only among selected meetings. An unused section with overlapping meetings remains a valid catalog declaration. Add `REQUIRE catalog_rooms_ok();` to inspect room conflicts across the catalog.
- With only OPTIONAL courses, `MAXIMIZE min_gap();` may prefer one class (1440min sentinel) and `MINIMIZE idle_time();` may prefer an empty or one-class schedule (0min). Use e.g. `REQUIRE total_credits() >= 6;` to request a minimum workload. Travel, room and seat checks must be explicitly requested.
