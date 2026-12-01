# Fix round $round: the skill `$family_id` fails $failing dev trials

A small student model followed SKILL.md (and render.py, when the manifest names one) on the dev cases
below and the checker rejected its output. Change SKILL.md, scripts/render.py or the two manifest keys
named below so the student gets these right without breaking the cases it already passes. The checker, the
tests and the generators are fixed: do not try to change them.

## How to fix

- Read each FIX line: it says what the checker wants. Teach the general rule, never one case's answer.
- Keep SKILL.md short (at most 150 lines) and concrete: steps, the output shape and one worked example.
- Move mechanical work (parsing, arithmetic, formatting) into render.py when a script can do it.

## The renderer

- The runner calls `python3 -I scripts/render.py --input <file>`, where the file holds the student's raw
  reply and nothing else: render.py never sees the case input, so the student must copy into its reply every
  value render.py needs. Only render.py is copied in: it may import the Python standard library only.
- Exit 0: stdout, stripped, is the final answer the checker grades. Anything on stderr is appended to it on a
  new line, so write nothing to stderr on success.
- Any other exit code: the attempt fails and stdout plus stderr go back to the student as its FIX feedback,
  so print a `FIX:` line that says what to change in the reply. It runs with a 15 second limit.
- The student's reply follows `output_schema`. When render.py takes over arithmetic, change `output_schema`
  to the fields the student extracts, and teach SKILL.md to output exactly those fields.
- In manifest.json you may change only `"renderer"` and `"output_schema"`; every other key must stay as it is.
  `output_schema` stays a JSON Schema object with `"type": "object"`.
- render.py exists if and only if the manifest names it: write both `"renderer": "scripts/render.py"` and the
  file, or neither.

## Failing rows

$rows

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
