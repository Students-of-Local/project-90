---
name: s0872
description: Document each client treatment objective's progress status from session data, as a structured record.
---

# Document Client Progress Toward Treatment Objectives (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose.

{"client_code": "<copied client code>", "objectives": [{"objective_id": "<copied objective label>", "status": "met|progressing|not_progressing", "documentation": "<exact sentence for the status>"}]}

## Steps

1. Copy the client code exactly, with original capitalization and characters.
2. For each objective, in input order, copy its label exactly.
3. Read the target percent and measured percent.
4. Assign status:
   - met: the recorded status says criterion met, objective met, or mastered.
   - progressing: the recorded status says progressing, emerging, or partial progress.
   - not_progressing: the recorded status says no progress, not progressing, or regressed.
5. Copy the documentation sentence that matches the status exactly.

## Traps (Do Not Do These)

- Do not change the capitalization of client codes or objective labels.
- Do not write any documentation sentence other than the three given.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Client CL-4471. Obj 1: target 80%, measured 84.5%, criterion met. Obj 2: target 70%, measured 52%, progressing.
Output:
{"client_code": "CL-4471", "objectives": [{"objective_id": "Obj 1", "status": "met", "documentation": "Objective met at target criterion."}, {"objective_id": "Obj 2", "status": "progressing", "documentation": "Objective progressing toward target criterion."}]}
