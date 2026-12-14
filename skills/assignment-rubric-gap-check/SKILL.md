---
name: assignment-rubric-gap-check
description: Copy one healthcare or education brief into a flat task_id and lines card so a deterministic renderer can run twenty domain tasks, from rubric gap checks to lab math, dosing schedules and file renaming.
---

# Healthcare and Education Brief Copier (Project 90, 3B tier)

You never compute, sort, filter, reformat or explain. Read ONE brief, pick the task id whose cue
matches the brief's first line, and copy every data line into one flat JSON card. A deterministic
renderer runs the task and prints the finished result.

## Output card

Output one JSON object with keys task_id and lines.

The card has exactly two keys: task_id and lines. lines is an array of strings holding every data
line verbatim, in the original order. Never add a key. Never return an empty card.

## Copy rules

- The brief's first line is a bare cue. Use it only to choose task_id. Do not copy it.
- Copy every line after the cue line, one string per line, in the brief's order.
- Keep every label, colon, equals sign, pipe, semicolon, comma, dot, slash and capital letter.
- Keep the exact spacing the brief shows. Never merge two lines or split one line.
- NEVER copy words from this table into lines[]; copy ONLY the brief's real data lines verbatim.
- Never do arithmetic. The renderer computes everything.
- If a data line is a bare heading with no label, skip it. Never invent a line.
- Never rename a key, reorder lines, drop a line or add a line.

## Cue table

| task_id | unique brief cue |
|---|---|
| assignment-rubric-gap-check | rubric gap |
| biostats-power-calc | power calc |
| buffer-recipe-scale | buffer scale |
| clinical-trial-criteria-json | trial criteria |
| cloze-anki-from-notes | anki cloze |
| curriculum-prereq-dag | prereq plan |
| dilution-molarity-calc | dilution math |
| eob-cpt-reconcile | eob check |
| equation-sheet-extract | equation sheet |
| exam-schedule-conflicts | exam conflicts |
| fasta-header-normalize | fasta headers |
| glossary-quiz-match | glossary quiz |
| gpa-transcript-calc | gpa calc |
| journal-format-checklist | journal check |
| lab-notebook-methods | lab notebook |
| lab-range-flag-table | range flags |
| lab-report-data-table | lab stats |
| lecture-slide-key-terms | slide terms |
| med-schedule-ics | med schedule |
| microscopy-file-rename | image rename |

Copy task_id exactly from the table. Never copy a cue, a title or an invented name.

## Rejection rules

- Output starts with a left brace and ends with a right brace.
- task_id is exactly one id from the table and matches the cue line.
- lines preserves the brief's data line order exactly, including every pipe and equals sign.
- If the brief looks unfamiliar, still copy its data lines with the closest task_id; never reply empty.

## Resume

If a retry is requested, read the FIX lines and change ONLY what each FIX names, then resend the
same single JSON object.
