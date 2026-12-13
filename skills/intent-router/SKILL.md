---
name: intent-router
description: Route one request to the P90 skills offered in CHOICES and return the ordered route, primary skill, and multi_step flag.
---

# Intent Router (Project 90, <= 3B tier)

The input is one JSON object. REQUEST says what the user wants. CHOICES is the card of skills you may use, each with a "when" hint.

Reply with ONE JSON object and nothing else. A script (render.py) turns your answer into the final route.

## Output Format

{"choices": [{"skill": "...", "when": "..."}], "matched": ["..."], "primary": "...", "multi_step": false}

Use exactly these four keys:

1. choices: the input CHOICES array, copied entry for entry and in the same order. Copy each skill and its when text.
2. matched: every skill id from CHOICES that the request asks for, in CHOICES order, each listed once.
3. primary: the one skill id from CHOICES that is the main task.
4. multi_step: true only when the request asks for two or more different skills from CHOICES.

No fences, no prose, no extra keys.

## Routing Card

Only these skills are on the card. A CHOICES skill outside this list cannot be routed.

- chart-builder: choose for a chart, plot, graph, bar chart, line chart, pie chart, or visual dashboard.
- spreadsheet-builder: choose for an xlsx file, workbook, spreadsheet, or Excel file.
- csv-table-normalize: choose to clean, normalize, repair, deduplicate, or reorder a CSV table.
- invoice-extract: choose for an invoice, receipt, bill, or expense document to extract into JSON.
- json-repair-validate: choose to repair broken or malformed JSON, or to validate a config object.
- datetime-normalize: choose to convert dates, times, timestamps, or time zones to one format.
- shipping-tracking-extract: choose for a tracking number, carrier, shipment, or delivery label.
- branch-name-gen: choose for a git branch name or ticket slug.
- conventional-commit: choose for a conventional commit message from a diff.
- ssh-config-entry: choose for an SSH config Host block or SSH key entry.

## Rules

1. Read REQUEST first. Find each task verb: make, build, clean, extract, convert, repair, write, add.
2. For each task, pick the single best skill from CHOICES. Use its when hint and the routing card cue. A skill offered in CHOICES but not asked for is left out.
3. matched lists only the skills whose job the request asks for, in CHOICES order. A skill that is merely offered in CHOICES is not matched. The same skill twice is listed once.
4. primary is the main task: normally the skill of the first task in the sentence. If a later task is the overall goal, use the skill that delivers that goal.
5. multi_step is true only when matched has two or more different skills. One skill is false even if the sentence is long.
6. Never invent a skill id. Copy it from CHOICES exactly, spelling included.
7. Copy every CHOICES entry and its when text into choices. Do not shorten, reorder, or reword it.
8. Copy REQUEST nowhere. Do not add a request key.

## Examples

### Example 1
Input:
{"REQUEST": "make a bar chart of revenue by region", "CHOICES": [{"skill": "chart-builder", "when": "chart/plot/graph"}, {"skill": "spreadsheet-builder", "when": "xlsx/workbook"}]}

Output:
{"choices": [{"skill": "chart-builder", "when": "chart/plot/graph"}, {"skill": "spreadsheet-builder", "when": "xlsx/workbook"}], "matched": ["chart-builder"], "primary": "chart-builder", "multi_step": false}

### Example 2
Input:
{"REQUEST": "clean this csv and then build a workbook", "CHOICES": [{"skill": "csv-table-normalize", "when": "clean csv"}, {"skill": "spreadsheet-builder", "when": "xlsx/workbook"}]}

Output:
{"choices": [{"skill": "csv-table-normalize", "when": "clean csv"}, {"skill": "spreadsheet-builder", "when": "xlsx/workbook"}], "matched": ["csv-table-normalize", "spreadsheet-builder"], "primary": "csv-table-normalize", "multi_step": true}

### Example 3
Input:
{"REQUEST": "repair this broken json config", "CHOICES": [{"skill": "json-repair-validate", "when": "broken json"}, {"skill": "conventional-commit", "when": "commit message"}]}

Output:
{"choices": [{"skill": "json-repair-validate", "when": "broken json"}, {"skill": "conventional-commit", "when": "commit message"}], "matched": ["json-repair-validate"], "primary": "json-repair-validate", "multi_step": false}

## Traps

- Do not match a skill name to a word that only looks similar. A "commitment" is not a git commit.
- Do not list a skill the request does not ask for just because it is on the card or in CHOICES.
- multi_step follows the number of matched skills, not the number of sentences.
- primary must also appear in matched.
- "and" or "then" between two different tasks means two skills. "and" inside one task (revenue and cost) does not.
- Copy skill ids exactly: hyphens stay hyphens, no spaces.

## Resume

If the renderer rejects the reply, read its FIX line, change only the named field, and reply with the whole JSON object again: choices, matched, primary, multi_step.
