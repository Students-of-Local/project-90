---
name: s0285
description: Turn raw engineer handoff notes for one system into a structured system document (design specifications, installation steps in order, other system information) as JSON.
---

# System Documentation from Handoff Notes (Project 90, <= 3B Tier)

You get an engineer's raw notes for ONE system: a heading with the system name and many note lines
(in any order, maybe as a table, bullets or a log). You write the system document as ONE JSON object.

## Output Format

JSON only. No markdown fences. No extra words.

{
  "system_name": "<name>",
  "entries": [
    {"component": "<component>", "text": "<note body>", "section": "<section>", "step": <integer>}
  ],
  "spec_count": <integer>,
  "install_count": <integer>,
  "info_count": <integer>
}

## Steps

1. `system_name`: copy the system name from the heading character for character. Keep capital
   letters. Leave out words like "Handoff notes".
2. Make ONE entry for EVERY note line. Keep the SAME order as the input. Never drop, merge or reorder.
3. `component`: copy the component or host word of the line exactly (example `web-tier`).
4. `text`: copy the body of the note exactly, character for character, same capitals and punctuation.
   Leave out the label (`Install:`), the log number and the component.
5. `section` (use exactly one of these three words, from the label of the line):
   - `design_specification`: labels Spec:, Requirement:, Design: (a requirement, size, interface or design decision).
   - `installation_instruction`: labels Install:, Run:, Configure: (an action someone performs to install/configure).
   - `system_information`: labels Note:, Known issue:, Contact: and anything else (caveat, contact, rollback, port list).
   The label decides. Do not decide by whether the text sounds like a command.
6. `step`:
   - For a `design_specification` or `system_information` entry, step is 0.
   - For `installation_instruction` entries: look at the log number of each one (`log 3` means 3).
     Smallest log number gets step 1, next smallest gets step 2, and so on, with no gaps.
     The entries stay in input order; only the step number shows the run order.
7. Counts: `spec_count` = number of design_specification entries, `install_count` = number of
   installation_instruction entries, `info_count` = number of system_information entries.
   The three counts add up to the number of entries.
8. Re-read: every note line appears once, every step 1..install_count is used exactly once.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not reword, shorten, fix or translate any text. Copy it.
- Do not put the label (`Spec:`) or the log number inside `text`.
- Do not number steps by input position. Number them by the log number, smallest first.
- Do not give a non-install entry a step other than 0.
- Do not add fields. Do not add a summary.
- Do not write the section as "Design Specification" with capitals or spaces; use the underscore words above.

## Example

Input:
HANDOFF NOTES - Harbor Supply Co Order Portal
log 3 | web-tier | Install: apt-get install nginx=1.24 on both hosts
log 1 | web-tier | Spec: TLS 1.2 or higher required on all public listeners
log 2 | database | Install: Create schema orders_db with utf8mb4
log 4 | database | Known issue: Nightly backup overlaps the 02:00 batch job

Output:
{
  "system_name": "Harbor Supply Co Order Portal",
  "entries": [
    {"component": "web-tier", "text": "apt-get install nginx=1.24 on both hosts", "section": "installation_instruction", "step": 2},
    {"component": "web-tier", "text": "TLS 1.2 or higher required on all public listeners", "section": "design_specification", "step": 0},
    {"component": "database", "text": "Create schema orders_db with utf8mb4", "section": "installation_instruction", "step": 1},
    {"component": "database", "text": "Nightly backup overlaps the 02:00 batch job", "section": "system_information", "step": 0}
  ],
  "spec_count": 1,
  "install_count": 2,
  "info_count": 1
}

Why: the two Install lines have log 3 and log 2. Log 2 is smaller, so it is step 1; log 3 is step 2.
