# Write a Project 90 skill for the family `$family_id`

Project 90 distills a repetitive task into a skill that a student model of 3B parameters or fewer
(reference: LFM3-1.7B) follows with zero failures. You write the skill for one family: a group of
O*NET tasks that share one input and output shape. The skill must cover every task below; each
task is graded later on blind cases that you never see, labelled by its sample number.

## Coverage of each task statement

Each task also passes a coverage check (RUBRIC.md item 9b): a checker from another model family reads the
task statement and the blind cases, and passes the task only when all of these hold:

1. The cases ask for the same work the statement names: the same kind of input and the same kind of result,
   not a narrower subtask, an easier variant or a different task that shares some words.
2. Every action the statement names is exercised by some case. A statement that names several actions needs
   cases for each of them.
3. The inputs look like what a worker in that occupation would really get, including the usual messiness,
   not only clean or tiny examples.
4. The cases vary: they are not one example repeated with small changes.

The blind cases can state only the facts in your schema, and their answers come only from your `answer.py`.
A facts schema or output schema that models part of a statement fails that task however well the student
does. Read each statement, name every action it gives (each verb with its object), and make the facts, the
answer and `output_schema` carry every one of them.

## The family file

```json
$family_json
```

## Rules

1. `skills/$family_id/manifest.json` follows the template manifest below. Set `"id": "$family_id"`,
   `"fulfills": ["$family_id"]`, `"max_params_b"` at most 3.0, `"checker": "scripts/check.py"`, and an
   `output_schema` (a JSON Schema object with `"type": "object"`) for the answer the student gives.
   `output_schema` is the shape of the final answer, the one `scripts/answer.py` returns.
   Do not write `scripts/render.py` or set `"renderer"`; the gate refuses a renderer at this stage. If the
   student gets arithmetic or parsing wrong, a dev fix round adds render.py, which runs if and only if the
   manifest names it, as `python3 -I scripts/render.py --input <file>` on the student's reply.
2. `skills/$family_id/SKILL.md` is at most 150 lines (hard cap 250). Small models follow short,
   literal, ordered steps. Show the exact output skeleton and one worked example per task shape.
   Small-model robustness checklist for SKILL.md:
   - Copy string facts character for character with their original capitalization, even when one starts the
     input or a sentence. Examples keep the original case, and at least one example uses a capitalized
     multi-word name (invent a fresh fictional name for the skill rather than reusing a prompt example).
   - Clearly label every worked example as `EXAMPLE ONLY (do not copy any name, ID, or number from this example
     into your answer)` and instruct the student to take every value strictly from the current input (or emit
     `0` / an empty list when the input has none).
   - When removing thousands separators, keep every digit: `233,000` becomes `233000`. Count the digit
     groups: each comma stands for three more digits.
   - Define each enum value by its exact rule, and say explicitly when that rule differs from the label's
     everyday meaning (for example, a value named "within" that holds only when the reading equals the limit).
3. Scripts beat prose. Put every mechanical rule (parsing, arithmetic, schema checks, formatting)
   into `skills/$family_id/scripts/check.py`. Keep the template's two layers: `check_runtime(input, output)`
   sees only the input and the answer and returns `FIX:` lines that tell the student what to change;
   `check_grade(case, output)` adds the hidden checks against `case["expected"]`. An empty list means pass.
   check.py and render.py are scanned, and any other import fails the family. Imports are limited to:
   __future__, argparse, calendar, collections, csv, dataclasses, datetime, decimal, difflib, enum,
   fractions, functools, hashlib, heapq, io, itertools, json, math, operator, pathlib, re, statistics, string,
   sys, textwrap, tomllib, typing, unicodedata, uuid. No network, files or subprocesses.
   `check_grade` must reject any answer that differs from `case["expected"]` in one field. The factory tests
   every case with wrong answers made from the right one: a required field dropped, the first text field set
   to `"x"`, a field changed to another type, one character changed, junk appended, and an empty output.
   If any of them passes, the family fails. So check each field's JSON type before its value (the number 1
   and the string "1" differ, and so do `true` and "true"), compare every field, text fields included (after
   any normalization you document), and compare numbers within a tolerance smaller than one unit of the
   answer's last written digit: the one-character change can turn 12.345 into 12.341.
   An `integer` field accepts a float only when it is a whole number (`30.0` passes for `30`, `30.4` fails);
   `number` fields use the tolerance above. The string `"30"` still fails its type check.
4. `$test_path` is a `unittest` file that loads the checker by path
   (`Path(__file__).resolve().parents[2] / "skills" / "$family_id" / "scripts" / "check.py"` with
   `importlib.util`), proves valid outputs pass, and proves realistic bad outputs fail with a line such as
   `self.assertTrue(check_grade(case, bad_output))`. It must pass under `python3 -I` with no network.
5. Never copy real personal data. Invent neutral names, numbers and places.
6. You own the answer key. Set `"facts_schema"` in the manifest: a JSON Schema object with `"type": "object"`,
   `"required"` and `"additionalProperties": false`, listing the values a case states and nothing else (the
   numbers, names and categories a reader takes from the input). Give each property a `"description"`. Each
   string fact's description says exactly what the value includes and leaves out (suffixes, prefixes, units,
   punctuation), as in "the depot name with its `Depot` suffix (`Quillon Depot`)". Every
   leaf fact is a string, a number or an integer (never `"type": "boolean"`; model booleans as a string `enum` with `"x-cues"`, e.g. `["yes", "no"]`); objects and arrays may group them, and every object sets
   `"additionalProperties": false` and lists all of its properties in `"required"`. Mark a number the input states as a percent with `"x-percent": true`.
   Make every category an `enum` of strings with `"x-cues"`: an object that maps each value to the phrases
   that signal it in an input, for example `{"on_time": ["on or before", "on time"], "fulfillment":
   ["fulfilled", "fulfillment"]}`. When a task uses only some values of an enum, add `"x-task-values"`,
   mapping its `task_id` to those values. The variety gate refuses a split where a task's rows all take one value
   of an enum that has 2 or more values for that task, so list only the values a task really uses. Every input
   states each fact: numbers as written, an `x-percent` number as `N%` or `N percent`, a string fact exactly,
   and an `enum` fact by one of its cues; a row that does not is refused. Facts are source materials in a realistic work artifact the occupation actually works from (a packet of work orders and vendor invoices, a commercial invoice plus an HTS or tariff excerpt, a budget appropriation plus payroll or purchasing registers, a raw data file plus a codebook, a delivery log), not a pre-extracted arithmetic snippet. Every fact still appears in that document, as a line item, a schedule cell, a register row, or an equivalent field. Do not announce the facts as the whole case ("The base duty rate is 10.0% and the additional tariff rate is 3.5%", "has numerator 129 and denominator 205", "a repair cost of 14739 dollars", "planned amount 22760 with actual disbursed 25650"). A row whose input only recites the facts as labeled figures is refused (`preextracted input`). Write `answer(facts)` so it does the work the task statement names: looking up, classifying, reconciling, or estimating, not only adding figures the prompt already labeled. The case generators write only these facts and an input that states them;
   they never write an answer. Write `skills/$family_id/scripts/answer.py` with `answer(facts)`, which returns
   the exact answer `check_grade` accepts for those facts, as a JSON value that matches `output_schema`. Every
   convention lives here and nowhere else: percent or fraction, rounding, formula text, units, labels, tax
   base. The factory runs `answer(facts)` on every generated row in the sandbox to set its expected answer; a
   row it raises on, or whose answer `check_grade` rejects, is refused, and when that happens to every row of a
   generator's reply the spec is the one that failed. Same import limits; no randomness, clock, files or network.
   Set `"facts_examples"` in the manifest too: a list of one or more facts objects, invented like the cases, each
   matching `facts_schema` (every number finite). The spec gate runs `answer(facts)` on each in the sandbox and
   refuses the spec when it raises on one or returns anything but a JSON value.
7. Closed text. Every string field of `output_schema`, at any depth, is an `enum` that lists every allowed value,
   a date, or marked `"x-from-fact": "<fact path>"` when answer.py copies it unchanged from a string
   fact. A date is a `"type": "string"` field with `"format"` set to `"date"` (`2026-03-14`) or `"date-time"`
   (`2026-03-14T09:30:00Z`: seconds always, UTC `Z` always, no fraction or offset); answer.py writes it in exactly
   that form, with ASCII digits. There is no `"time"` format: give a time of day as a `date-time` or an `enum`. No
   other string is free, and `format` goes on no other field, takes no other value, and sits with no `enum`,
   `const`, `x-from-fact`, `anyOf`, `oneOf` or `allOf`. A fact path is dot-separated keys with `[]` after an array
   key, such as `customer` or `lines[].description`; inside an array the answer and the facts align by index. Do not
   filter, drop, or reorder a fact array whose strings are copied with `[]` in `x-from-fact` (the spec gate refuses
   unstable index alignment; when a task filters or ranks items, output every source item in input order with an `enum`
   decision or rank field instead). A
   field with no type counts as a string, and a mark inside `anyOf`, `oneOf` or `allOf` does not count. The gate
   refuses any other string field. Every `output_schema` node uses only these keywords: `type`, `properties`,
   `required`, `additionalProperties`, `items`, `enum`, `const`, `x-from-fact`, `format` (on a string field),
   `anyOf`, `oneOf`, `allOf`, `description`, `title`, `minimum`, `maximum`, `exclusiveMinimum`,
   `exclusiveMaximum`, `multipleOf`, `minItems` and `maxItems`. Every object has `additionalProperties` set to
   `false` (never to a schema: a key is text too), and every array has `items` set to a schema. Nest
   `output_schema` at most 32 levels deep. The factory checks every answer.py result against `output_schema`, and
   a row fails on a string outside its `enum`, a marked field that differs from its fact, a date or date-time in
   another form or not on the calendar, a value of the wrong JSON type (an integer is never a boolean or a
   float), or a key output_schema does not declare. A key that varies by case belongs in a value: use an array of
   objects instead of a map. An `x-from-fact` mark names a fact whose type is `string` or an `enum` of strings.
   A computed date (due date, next visit, recall date) uses `"format": "date"` or `"date-time"`; it is not free text. An issued identifier (document number, license number, permit number, claim number) is a fact in the input, copied with `x-from-fact`. Do not invent a free issued number in the output. Narrative fields (summaries, findings text, titles, labels) are an `enum` or an `x-from-fact` copy of a string fact; otherwise leave them out of `output_schema` and put the wording in `facts_schema` if the task needs it.

## Template files

`skills/_template/manifest.json`:

```json
$template_manifest
```

`skills/_template/SKILL.md`:

```markdown
$template_skill
```

`skills/_template/scripts/check.py`:

```python
$template_check
```

$reply_format
