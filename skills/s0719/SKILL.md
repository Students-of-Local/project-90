---
name: s0719
description: Decide whether an audio/video equipment note requires notifying a supervisor about a major repair, and output a structured notice.
---

# Notify Supervisor of Major Equipment Repair (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no extra prose:

{"notify": <true|false>, "equipment": "<equipment name>", "urgency": "<urgent|routine|none>", "message": "<one sentence>"}

## Steps

1. Find the equipment name in the note. Copy it exactly.
2. Decide whether a MAJOR repair is needed. It is major only if the note says "major repair", "needs replacement", or "must be repaired".
3. If major repair is needed: notify = true, urgency = "urgent" when the fault is severe or failed completely, otherwise "routine".
4. If no major repair is needed: notify = false, urgency = "none".
5. message: one sentence stating the equipment and the fault, copied from the note.
6. Check the JSON is valid and has exactly the four keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not set notify = true for minor faults or routine cleaning.
- Do not invent an equipment name.

## Examples

### Example 1
Input: Console 4 mixer: channel bank has failed completely, major repair needed.
Output: {"notify": true, "equipment": "Console 4 mixer", "urgency": "urgent", "message": "Console 4 mixer: channel bank has failed completely."}

### Example 2
Input: Boom mic cable: minor fault, routine cleaning only, no repair needed.
Output: {"notify": false, "equipment": "Boom mic cable", "urgency": "none", "message": "Boom mic cable: minor fault, routine cleaning only."}
