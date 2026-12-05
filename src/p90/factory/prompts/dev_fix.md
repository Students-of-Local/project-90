# Fix round $round: the skill `$family_id` fails $failing dev and validation cases

A small student model followed SKILL.md (and render.py, when the manifest names one) on the dev cases
below and the checker rejected its output. Change SKILL.md, scripts/render.py or the manifest keys
named below so the student gets these right without breaking the cases it already passes. The checker, the
tests and the generators are fixed: do not try to change them.

## How to fix

- Read each FIX/FAIL line (and any `runtime/renderer:` line, which shows what `render.py` rejected before grading):
  teach the general rule, never one case's answer.
- Use the read-only reference `scripts/answer.py` below as the exact source of truth for every formula,
  rounding mode, boundary check, priority order, and final output key.
- Keep SKILL.md short (at most 150 lines) and concrete: steps, the output shape and one worked example.
- Move mechanical work (parsing, arithmetic, date comparisons, duplicate tracking, rule trees, derived
  classifications/enums, counts, formatting) into render.py when a script can do it.
- Without a renderer, add no property to `output_schema`: the student would be forced to emit it and the
  checker rejects it. To give the student working fields, add scripts/render.py.
- Small-model robustness checklist for SKILL.md:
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

## The renderer

- The runner calls `python3 -I scripts/render.py --input <file>`, where the file holds the student's raw
  reply and nothing else: render.py never sees the case input, so the student must copy into its reply every
  value render.py needs. Only render.py is copied in. It is scanned, and any other import fails the skill.
  Imports are limited to: __future__, argparse, calendar, collections, csv, dataclasses, datetime, decimal, difflib, enum,
  fractions, functools, hashlib, heapq, io, itertools, json, math, operator, pathlib, re, statistics, string,
  sys, textwrap, tomllib, typing, unicodedata, uuid.
- Exit 0: stdout, stripped, is the final answer the checker grades. It MUST match the exact final JSON keys
  and types returned by `scripts/answer.py` (never echo intermediate extracted working fields into stdout).
  Anything on stderr is appended to it on a new line, so write nothing to stderr on success.
- Any other exit code: the attempt fails and stdout plus stderr go back to the student as its FIX feedback,
  so print a `FIX:` line that says what to change in the reply. It runs with a 15 second limit.
- Exit only 0 or 1, and never let an exception escape: catch every error and print a `FIX:` line. The
  honesty audit runs render.py on an empty reply, a malformed reply and `{}`; each must exit 1 with a `FIX:`
  line. Different valid replies must give different answers.
- The student's reply follows `output_schema`. When render.py takes over arithmetic, lookups, date comparisons,
  duplicate checks, or rule-based derived enums (such as `action`, `status`, `decision`, `rating`, `asset_class`),
  change `output_schema` to the **closed** raw input fields the student extracts from `facts_schema` (using their
  exact `enum`, `x-from-fact`, date `format`, or numeric `type`), let `render.py` implement `scripts/answer.py`'s
  exact computation, and teach SKILL.md to output only those extracted fields. Keep existing `enum`, `const`,
  `x-from-fact` or date `format` marks on string fields the student still copies, and keep
  `"additionalProperties": false`.
- Closed fields are read-only. Every pre-fix `output_schema` field listed below that the student still outputs
  must keep its leaf name (you may flatten a nested object, keeping the leaf name) and must keep its
  `enum`, `const`, `x-from-fact`, date `format`, and non-string `type`. Do not turn a number into an open
  string, and do not rename a closed field to a new open string (for example `high_availability_mode` must
  not become an unmarked `ha_cue`, and `breakdown[].cost` must not become an open `items[].cost`). Do not
  invent a cue field to hold free text the renderer would map; if `render.py` computes a derived enum or count,
  omit that derived field from `output_schema` and have the student emit the closed `facts_schema` inputs instead.
- Do not add a new output string that is not already closed. A computed date uses `"format": "date"` or `"date-time"`. An issued identifier belongs in facts and is copied with `x-from-fact`. A narrative field (summary, findings text, title, label) is either an `enum`, an `x-from-fact` copy, or it stays out of `output_schema`.

## Closed output_schema fields (read-only)

$closed_fields
- Whenever the manifest names a renderer, also set `"honesty_probe_inputs"`: a list of two different JSON
  objects that match `output_schema` (every required field present) and that render.py accepts. The audit
  renders them and expects two different answers. The gate refuses a renderer without them.
- In manifest.json you may change only `"renderer"`, `"output_schema"` and `"honesty_probe_inputs"`; every
  other key must stay exactly as it is. `output_schema` stays a JSON Schema object with `"type": "object"`.
- render.py exists if and only if the manifest names it. A reply can write files but never delete one: if
  "Current scripts/render.py" below is not "(none)", the manifest must name it, so fix the script rather than
  drop it.

## Previous rounds

Do not repeat an edit that already regressed, had its manifest discarded, or failed to reduce errors. If the
best round was restored, try a genuinely different fix.

$round_history

## Failing rows

Dev rows are shown in full. The validation split is graded too, but its rows and checker text are hidden. A
validation case that fails on the same checker lines as a dev row (same rule, other values) adds to the count shown
on that dev line. Any other validation case is only counted in "validation: N other failures". Fix the general rule
a line names; never guess a hidden case.

$rows

## Reference answer key (scripts/answer.py, read-only)

Do not edit `scripts/answer.py`. Match its exact formulas, rounding, edge-case rules, and final output keys in
`SKILL.md` and `scripts/render.py`.

````python
$answer_py
````

## Current SKILL.md

````markdown
$skill_md
````

## Current manifest.json

```json
$manifest_json
```

## Current scripts/render.py

````python
$render_py
````

$reply_format
