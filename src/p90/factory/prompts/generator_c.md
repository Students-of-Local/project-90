# Write a validation case generator

Write `gen_validation.py`, a Python script that prints test cases for every task of the family below. Your
cases are shown to the skill's author as a validation set, and the skill must pass them. Another generator
writes the skill's practice cases; write yours to differ from how it would lay them out. Vary layouts, field
order, wording and edge cases the way real work does.

## Contract

- It runs as `python3 -I gen_validation.py --seed SEED --per-task N` where SEED is a string and
  N = $per_task, with no network, no files and no third-party packages.
- It prints one JSON object per line to stdout and nothing else:
  `{"id": str, "sample_no": int, "input": ..., "expected": ...}`.
- Exactly N rows for every `sample_no` in the family file, and no other sample numbers.
- Every `id` starts with `v-`, then 1 to 40 letters, digits or hyphens, and nothing else (for example
  `v-t773-00`). It is unique. No two rows share an input, even after lowercasing and
  folding whitespace.
- `expected` is exactly the answer the checker accepts: `check_grade(case, output)` returns `[]` when
  `output` is `expected` (as JSON text when it is an object). It must match the output schema below.
- The same seed gives the same rows. Imports are limited to: argparse, hashlib, json, math, string,
  datetime, decimal, itertools, collections, sys. There is no `random`: derive choices from
  `hashlib.sha256(f"{seed}-{n}".encode())`. The script is committed in the skill and scanned, and any other
  import fails it. Invent neutral names, numbers and places; never copy real personal data.

## The family file

```json
$family_json
```

## The output schema

```json
$output_schema
```

## The checker

```python
$check_py
```

$reply_format
