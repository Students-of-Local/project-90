---
name: s0285
description: Sort an engineer's labelled system notes into design specification, installation instructions and system information, number the install steps, and count each section.
---

# System Documentation Sorter (Project 90, <= 3B Tier)

Input: raw notes about a system, usually one note per line, each starting with a label such as `Step:`.
Output: ONE JSON object. No ``` fences. No prose before or after.

## Output Format

{"system_name": "...", "entries": [{"text": "...", "section": "...", "step_no": 0}], "design_count": 0, "install_count": 0, "info_count": 0}

## Label table (label decides the section; ignore upper/lower case of the label)

Section `design_specification` (step_no is always 0):
- Requirement: / Req: / Must meet:
- Design: / Architecture: / Component:
- Interface: / API: / Protocol:

Section `installation_instruction` (these get step numbers):
- Prereq: / Prerequisite: / Before you install:
- Step: / Install: / Run:
- Verify: / Check: / Test after install:

Section `system_information` (step_no is always 0):
- Owner: / Contact: / On-call:
- Known issue: / Caveat: / Warning:
- Host: / Environment: / Network:

Note: `Verify:` and `Check:` lines are installation_instruction, and `Warning:` is system_information. Use the table, not the everyday meaning of the word.

## Steps

1. Find the system name: in the heading or a `System:` line. Copy only the name, with its original capitalization (example `Harbor Supply Co Inventory Portal`). Leave out words like `notes`, `build`, `System:`.
2. Go through the input from top to bottom. A line counts as a note only if it has a label from the table. The label may come after a bullet (`-`, `*`, `•`), a number (`3.`), or a table bar (`| Step |`). Skip headings, blank lines and lines with no label.
3. For each note, make one entry in the SAME order as the input. Never sort, merge or drop notes.
4. `text` = everything after the label and its colon to the end of the line, trimmed. Copy it character for character, keeping capitalization, numbers, paths, commas and ending punctuation. Do not include the label.
5. `section` = the section from the table.
6. `step_no`: keep a counter that starts at 0. For each installation_instruction entry add 1 to the counter and use it as step_no (first one is 1, then 2, 3...). The counter counts Prereq, Step and Verify lines together in input order. Design and info entries get step_no 0 and do not change the counter.
7. `design_count` = number of design_specification entries. `install_count` = number of installation_instruction entries (it equals the last step_no). `info_count` = number of system_information entries. The three counts add up to the number of entries.
8. Output the JSON.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not reorder notes so that prerequisites come first. Keep input order.
- Do not put the label (`Step:`) inside `text`.
- Do not change case, add or remove a final period, or fix typos in `text`.
- Do not make entries for headings or unlabelled lines.
- Numbers are JSON integers (`3`), never strings (`"3"`).
- Do not drop a note because it looks like a duplicate: every labelled line is an entry.

## Example 1

Input:
SYSTEM BUILD NOTES - Harbor Supply Co Inventory Portal

- Owner: Dana Whitfield, platform team
- Requirement: Support 400 concurrent users
1. Prereq: Install Java 17 on the host
2. Step: Run setup.sh --prod
3. Verify: Open /health and confirm status OK
- Known issue: Reports are slow after midnight
Random chatter about lunch.

Output:
{"system_name": "Harbor Supply Co Inventory Portal", "entries": [{"text": "Dana Whitfield, platform team", "section": "system_information", "step_no": 0}, {"text": "Support 400 concurrent users", "section": "design_specification", "step_no": 0}, {"text": "Install Java 17 on the host", "section": "installation_instruction", "step_no": 1}, {"text": "Run setup.sh --prod", "section": "installation_instruction", "step_no": 2}, {"text": "Open /health and confirm status OK", "section": "installation_instruction", "step_no": 3}, {"text": "Reports are slow after midnight", "section": "system_information", "step_no": 0}], "design_count": 1, "install_count": 3, "info_count": 2}

## Example 2 (table layout, no install lines)

Input:
System: Linden Clinic Scheduler
| Label | Note |
| API | REST over HTTPS, JSON bodies |
| Architecture | Three-tier: web, app, database |
| Network | 10.4.0.0/24 behind the clinic firewall |

Output:
{"system_name": "Linden Clinic Scheduler", "entries": [{"text": "REST over HTTPS, JSON bodies", "section": "design_specification", "step_no": 0}, {"text": "Three-tier: web, app, database", "section": "design_specification", "step_no": 0}, {"text": "10.4.0.0/24 behind the clinic firewall", "section": "system_information", "step_no": 0}], "design_count": 2, "install_count": 0, "info_count": 1}
