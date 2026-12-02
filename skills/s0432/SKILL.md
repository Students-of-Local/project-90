---
name: s0432
description: Produce a structured review/inspection checklist for a completed solar installation project as a JSON object.
---

# Solar installation checklist

Return one JSON object and nothing else. No markdown fence and no prose.

`items` has exactly six rows, in this order. Do not add a row. Do not repeat a check. Never use area `wiring`. `verify_torque` belongs only to `mounting`.

## Project

`project` is the site name copied from the input, character for character, with its original capitals. Every word of `project` must appear in the input in that order. A name that does not appear in the input is wrong. Sample names in this skill are not the job. Write `Harbor Supply Co` only when the input contains `Harbor Supply Co`.

If the input has `walkthrough of `, copy the capital-word run right after `walkthrough of ` and stop at the first lowercase word. Keep every word in that run, including `Field` and `Array`.

Otherwise use the first cue below that is followed by a word starting with a capital letter:

1. After `Project ` and before `:`.
2. Between the dashes in `Install record - Name -`.
3. After `for project `.
4. After `belonging to `.
5. After `on array `.
6. After `handed over `.
7. After `about `.
8. After `covers `.
9. After `record `.
10. After `entry `.
11. After `for `.
12. After `of `.
13. The capital-word run before ` is finished`.

The name is that unbroken run of words that each start with a capital letter. Stop at a colon, a period, a lowercase word, or a panel count. Copy every word in the run. Keep `Field`, `Array`, `Site`, `Co`, and `PV` when they sit in the run. `North Field Array` stays `North Field Array`.

Keep a number only when the word immediately before it is `Unit` (`Oak Unit 2`). Any other number is a panel count, including `1,024`, `0`, `1`, and `-9`. `1,024` is one count, 1024, and it is not part of the name. Do not write the count in the JSON.

These words can start the sentence or label a field. They are not the site name when they sit before the run: `After`, `Closeout`, `Completed`, `Crew`, `Final`, `Install`, `Installed`, `Inspection`, `Log`, `Memo`, `Project`, `Punch`, `Status`, `This`. A lowercase word before the name, such as `walkthrough`, does not end the search. The name starts at the cue. Read the grounding phrase from the whole input, including text after the project name.

Name from the cue:

- `Final walkthrough of North Field Array covered 18 panels. Status: grounding failed.` -> `North Field Array`
- `Project Harbor Supply Co: 48 panels installed. grounding verified.` -> `Harbor Supply Co`
- `Install record - Pine Ridge Solar - total panels: 1,024; grounding passed` -> `Pine Ridge Solar`
- `Status grounding failed for project West Barn PV with panels installed 0 at handover.` -> `West Barn PV`
- `After review grounding failed applies to the 12 panels belonging to Oak Unit 2 for the owner.` -> `Oak Unit 2`
- `Punch list result grounding passed on array Red Mesa Co with 3 panels at commissioning.` -> `Red Mesa Co`
- `Memo about Blue Heron Yard confirms grounding not verified and final panel count -1 for the inspector.` -> `Blue Heron Yard`
- `Installed panel quantity -9 for North Dock PV and the inspector marked grounding passed in the packet.` -> `North Dock PV`
- `Log entry Keystone Yard Shed reports panels 0 with grounding not verified in the closeout file.` -> `Keystone Yard Shed`
- `West Barn PV is finished. 4 panels. grounding passed.` -> `West Barn PV`

## Six rows

Change only `project` and the grounding status.

1. `array` / `verify_panel_count` / `pass`. Always `pass`. This `pass` does not mean the count was compared to a drawing. Zero, one, and a negative count are still `pass`.
2. `mounting` / `verify_torque` / `not_applicable`. Always `not_applicable`. The note has no torque result, so this status stays `not_applicable`.
3. `grounding` / `verify_grounding` / `pass` or `fail` from the phrase rule.
4. `documentation` / `verify_labels` / `not_applicable`.
5. `inverter` / `verify_inverter_commissioned` / `not_applicable`.
6. `documentation` / `verify_permits` / `not_applicable`.

Rows 5 and 6 are required. Stopping after the labels row is wrong.

## Grounding status

Use the first matching phrase. Order matters because `grounding not verified` contains the word verified.

1. `grounding not verified` -> `fail`. This is `fail`, not `pass` and not `not_applicable`. `not_applicable` would mean the note never mentions grounding. These notes do mention it. The word `verified` inside `not verified` does not mean `pass`.
2. `grounding failed` -> `fail`.
3. `grounding verified` -> `pass`.
4. `grounding passed` -> `pass`.

## Example (pass)

Input: `Project Harbor Supply Co: 48 panels installed. grounding verified.`

The project is `Harbor Supply Co` because that name is in this input. The count stays out of the JSON. `grounding verified` is `pass`.

Output:
{"project": "Harbor Supply Co", "items": [{"area": "array", "check": "verify_panel_count", "status": "pass"}, {"area": "mounting", "check": "verify_torque", "status": "not_applicable"}, {"area": "grounding", "check": "verify_grounding", "status": "pass"}, {"area": "documentation", "check": "verify_labels", "status": "not_applicable"}, {"area": "inverter", "check": "verify_inverter_commissioned", "status": "not_applicable"}, {"area": "documentation", "check": "verify_permits", "status": "not_applicable"}]}

## Example (fail)

Input: `Final walkthrough of North Field Array covered 18 panels. Status: grounding failed.`

`Final` is a label. The cue is `walkthrough of `. The project is `North Field Array` because those words are in this input. Keep `Field` and `Array`. Another site in the same sentence shape is copied instead: `Final walkthrough of Red Mesa Co covered 3 panels. Status: grounding failed.` has project `Red Mesa Co`. The count stays out of the JSON. `verify_panel_count` stays `pass`. `grounding failed` is `fail`.

Output:
{"project": "North Field Array", "items": [{"area": "array", "check": "verify_panel_count", "status": "pass"}, {"area": "mounting", "check": "verify_torque", "status": "not_applicable"}, {"area": "grounding", "check": "verify_grounding", "status": "fail"}, {"area": "documentation", "check": "verify_labels", "status": "not_applicable"}, {"area": "inverter", "check": "verify_inverter_commissioned", "status": "not_applicable"}, {"area": "documentation", "check": "verify_permits", "status": "not_applicable"}]}
