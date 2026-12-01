# Write the dev case generator for the family `$family_id`

The skill below is graded on cases made by a generator. Write `skills/$family_id/gen/gen_dev.py`, a
Python script that prints development cases for every task of the family.

## Contract

- It runs as `python3 -I gen_dev.py --seed S --per-task N` with S in 0, 1 and 2 and N = $per_task, with
  no network, no files and no third-party packages.
- It prints one JSON object per line to stdout and nothing else:
  `{"id": str, "sample_no": int, "input": ..., "expected": ...}`.
- Exactly N rows for every `sample_no` in the family file, and no other sample numbers.
- Every `id` starts with `d-`, then 1 to 40 letters, digits or hyphens, and nothing else (for example
  `d-s0-t773-00`). It is unique across all three seeds (put the seed and the sample number in it). No two rows
  share an input, even after lowercasing and folding whitespace.
- `expected` is exactly the answer the checker accepts: `check_grade(case, output)` returns `[]` when
  `output` is `expected` (as JSON text when it is an object). It must match the manifest's output schema.
- The same seed gives the same rows. Imports are limited to: argparse, hashlib, json, math, string,
  datetime, decimal, itertools, collections, sys. There is no `random`: derive choices from
  `hashlib.sha256(f"{seed}-{n}".encode())`.
- Vary the inputs the way real work varies: lengths, formats, spellings, edge cases. Invent neutral
  names, numbers and places; never copy real personal data.

## The family file

```json
$family_json
```

## The manifest

```json
$manifest
```

## The checker, `scripts/check.py`

```python
$check_py
```

$reply_format
