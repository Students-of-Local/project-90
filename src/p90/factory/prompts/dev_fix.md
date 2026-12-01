# Fix round $round: the skill `$family_id` fails $failing dev trials

A small student model followed SKILL.md (and render.py, when the manifest names one) on the dev cases
below and the checker rejected its output. Change SKILL.md or scripts/render.py so the student gets these
right without breaking the cases it already passes. The checker, the tests and the generators are fixed:
do not try to change them.

## How to fix

- Read each FIX line: it says what the checker wants. Teach the general rule, never one case's answer.
- Keep SKILL.md short (at most 150 lines) and concrete: steps, the output shape and one worked example.
- Move mechanical work (parsing, arithmetic, formatting) into render.py when a script can do it.

## Failing rows

$rows

## Current SKILL.md

````markdown
$skill_md
````

## Current scripts/render.py

````python
$render_py
````

$reply_format
