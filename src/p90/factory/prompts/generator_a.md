# Write the dev case generator for the family `$family_id`

The skill below is graded on cases made by a generator. Write `skills/$family_id/gen/gen_dev.py`, a
Python script that prints development cases for every task of the family. You write each case's input and
the facts it states; the family's answer key computes the expected answer from the facts.

## Contract

- It runs as `python3 -I gen_dev.py --seed S --per-task N` with S in 0, 1 and 2 and N = $per_task, with
  no network, no files and no third-party packages.
- It prints one JSON object per line to stdout and nothing else:
  `{"id": str, "sample_no": int, "input": ..., "facts": {...}}`, with no `expected` key: a row that has one
  is refused.
- Exactly N rows for every `sample_no` in the family file, and no other sample numbers.
- Every `id` starts with `d-`, then 1 to 40 letters, digits or hyphens, and nothing else (for example
  `d-s0-t773-00`). It is unique across all three seeds (put the seed and the sample number in it). No two rows
  share an input, even after lowercasing and folding whitespace.
- `facts` matches the manifest's `facts_schema`: every required key, only its keys, the right JSON types,
  and only listed `enum` values. State every fact in the input, the way a real document would: each
  number in digits (thousands commas and a currency sign are fine), an `x-percent` number as `N%` or
  `N percent`, each string fact exactly as written, same case, as whole words, and each `enum` fact by one
  of the phrases its `x-cues` list for that value. A row whose input does not state a fact is refused.
  A string fact is never empty or only whitespace (`""`, `" "`): it states nothing, so its row is refused.
  Write a negative number with its minus sign right before the digits, as in `balance -5`. Separate numbers
  in a list with a comma and a space; a comma directly between digits reads as a thousands separator.
- Facts are source materials in a realistic work artifact, not a pre-extracted arithmetic snippet. The input must be the kind of document the occupation actually works from: a packet of work orders and vendor invoices, a commercial invoice plus an HTS or tariff excerpt, a budget appropriation plus a payroll or purchasing register, a raw data file plus a codebook, a delivery log, or the equivalent. Every needed fact still appears in that document, as a line item, a schedule cell, a register row, or an equivalent field. Do not announce the facts as the whole case ("The base duty rate is 10.0% and the additional tariff rate is 3.5%", "has numerator 129 and denominator 205", "a repair cost of 14739 dollars", "Transaction TXN-961 for other was 1813 dollars", "planned amount 22760 with actual disbursed 25650", "Record REC-702 has value 1.61 and weight 4.24"). `answer.py` does the work the task statement names: looking up, classifying, reconciling, or estimating, not only adding figures the prompt already labeled. A row whose input only recites the facts as labeled figures is refused (`preextracted input`).
- The same seed gives the same rows. Imports are limited to: argparse, hashlib, json, math, string,
  datetime, decimal, itertools, collections, sys. There is no `random`: derive choices from
  `hashlib.sha256(f"{seed}-{n}".encode())`.
- Cover each task statement in full: every action the statement names (each verb with its object) is
  exercised by some of that task's rows, with the same kind of input and result the statement names, not a
  narrower subtask or an easier variant. A coverage check (RUBRIC.md item 9b) reads each statement and the
  blind cases and fails a task whose cases leave out part of its work.
- Vary each task's rows, counting all three seeds together: when an `enum` fact can take 2 or more values
  for a task (its `x-task-values` list for that task, else its whole `enum`), the task's rows use at least 2
  of them, and at most half of the task's rows share one wording once every run of digits reads as `0` and
  every run of whitespace as one space. Changing only the numbers is not variety. Otherwise the whole set is
  refused.
- Vary the inputs the way real work varies: lengths, formats, spellings, edge cases. Invent neutral
  names, numbers and places; never copy real personal data.
- Vary the surface form too, counting each task's rows across all three seeds, so dev rows look as varied as the
  documents the skill meets later:
  - Put a string fact (a name) as the first words of the input in some rows and mid-sentence in others,
    always written exactly as the fact, same case.
  - Write numbers of 1,000 or more with thousands commas (`233,000`) in some rows and as plain digits
    (`233000`) in others.
  - Name a figure by its abbreviation (`YTD`, `PO`, `qty`) in some rows and only in plain words in others.
  - Lay the input out 3 ways across a task's rows: a register or table with other rows and columns around the
    figures, running prose, and a packet of several short documents. Change the field order too, and name each
    fact at least 2 ways across the rows (a synonym or an abbreviation), so no one layout or label is the only
    one the skill sees. Only the label changes: an enum value still uses one of its `x-cues` phrases, and a
    string fact is still written exactly. Every figure still sits among the document's other content: a bare form of one labeled
    figure per line is refused (`preextracted input` or `fact not in input`). Blind cases are laid out by
    another writer.
  - When an enum's value names could be read in their everyday sense (within, below or above a limit; on or
    over budget), phrase the comparison with everyday synonyms (maximum, limit, ceiling, cap) and include
    values on both sides of the boundary and exactly at it.

## The family file

```json
$family_json
```

## The manifest

```json
$manifest
```

$reply_format
