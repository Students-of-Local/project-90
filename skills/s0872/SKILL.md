---
name: s0872
description: Convert a speech therapy session note into per-objective percent accuracy and progress status as JSON.
---

# Client Progress Documentation (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"client_code": "<code>", "objectives": [{"name": "<objective>", "percent_accuracy": <number>, "status": "met|progressing|not_met"}]}

## Steps

1. Copy the client code exactly.
2. For each objective, copy its name exactly.
3. percent_accuracy = correct / attempts * 100, rounded to 1 decimal place.
4. status: "met" if the note says met/mastered; "progressing" if it says progressing/making progress/emerging; "not_met" if it says not met/no progress/unchanged.
5. Keep objectives in the order they appear.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent objectives or counts.
- Do not use a fraction; percent_accuracy is a number from 0 to 100.

## Examples

### Example 1
Input: Client C-114. Initial /s/ in words: 8 of 10 correct, progressing.
Output: {"client_code": "C-114", "objectives": [{"name": "Initial /s/ in words", "percent_accuracy": 80.0, "status": "progressing"}]}
