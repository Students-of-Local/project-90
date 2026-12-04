---
name: s0285
description: Turn an engineer's working notes for a system into a JSON documentation index (design specifications, installation instructions, other system information) with installation steps in run order.
---

# System Documentation Index (Project 90, <= 3B Tier)

Input: working notes for one system. A header line gives the system name and release. Then one line per note:
`seq <number> | <entry id> | <component>: <sentence>`

Output: ONE JSON object. No ``` fences, no prose before or after.

## Output Format

{"system_name": "...", "release": "...",
 "entries": [{"entry_id": "...", "component": "...", "section": "...", "install_order": 0}],
 "design_specification_count": 0, "installation_instructions_count": 0,
 "system_information_count": 0, "missing_section": "none"}

## Steps

1. Copy `system_name` from the header character for character (keep capital letters, e.g. `Harbor Billing Portal`).
2. Copy `release` from the header: the label after the word `release`, without the word `release` (`release 3.2.0` gives `3.2.0`).
3. Make one object in `entries` for EVERY note line, in the SAME order as the notes (do not sort, do not skip).
   - `entry_id`: copy exactly (`N-03`).
   - `component`: copy exactly, same capitals (`Auth Gateway`, `db-02`).
4. Pick `section` by the sentence. Test in this order, first match wins:
   - `system_information`: the sentence has `known issue`, `FYI` or `for reference` (a remark, not an order and not a requirement).
   - `design_specification`: the sentence has `must`, `shall` or `design limit` (what the system has to do, or a limit).
   - `installation_instructions`: the sentence has `install`, `run the` or `copy the` (a setup action).
   - Nothing matched: use `system_information`.
5. `install_order` (a whole number):
   - For notes whose section is not `installation_instructions`: 0.
   - For `installation_instructions` notes: look only at their `seq` numbers. The smallest seq gets 1, the next smallest 2, and so on. Compare numbers as numbers (9 is smaller than 10). Do not use the line position.
6. Counts: count the entries of each section into `design_specification_count`, `installation_instructions_count`, `system_information_count`. The three counts add up to the number of entries.
7. `missing_section`: the first section in this list that has count 0: `design_specification`, then `installation_instructions`, then `system_information`. If none has count 0, write `none`.
8. Re-read: same number of entries as note lines, install_order values 1..k with no repeats, valid JSON.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not reorder `entries`; only `install_order` carries the run order.
- Do not use `seq` as `install_order`; use its rank among install notes only.
- Section names are exactly: `design_specification`, `installation_instructions`, `system_information` (note: `system_information` is also the place for known issues and FYI remarks, not only hardware facts).
- Do not add keys. Do not change capitalization of names.

## Examples

### Example 1
Input:
Working notes - Harbor Billing Portal - release 3.2.0
seq 40 | N-03 | Auth Gateway: run the installer script with the --silent flag
seq 10 | N-01 | db-02: must hold 500 concurrent connections (design limit)
seq 25 | N-02 | Auth Gateway: FYI nightly backup at 02:00, known issue with slow restore
seq 15 | N-04 | db-02: install the db-agent package first

Output:
{"system_name": "Harbor Billing Portal", "release": "3.2.0", "entries": [{"entry_id": "N-03", "component": "Auth Gateway", "section": "installation_instructions", "install_order": 2}, {"entry_id": "N-01", "component": "db-02", "section": "design_specification", "install_order": 0}, {"entry_id": "N-02", "component": "Auth Gateway", "section": "system_information", "install_order": 0}, {"entry_id": "N-04", "component": "db-02", "section": "installation_instructions", "install_order": 1}], "design_specification_count": 1, "installation_instructions_count": 2, "system_information_count": 1, "missing_section": "none"}

(Install seqs are 40 and 15: 15 is smaller so N-04 gets 1, N-03 gets 2.)

### Example 2 (a section is empty)
Input:
Handover notes - Quillon Depot Tracker - release 1.8
seq 5 | A-01 | Scanner Hub: shall sync every 30 seconds
seq 9 | A-02 | db-02: for reference, backups run at 02:00
seq 7 | A-03 | Label Printer: must print within 2 seconds

Output:
{"system_name": "Quillon Depot Tracker", "release": "1.8", "entries": [{"entry_id": "A-01", "component": "Scanner Hub", "section": "design_specification", "install_order": 0}, {"entry_id": "A-02", "component": "db-02", "section": "system_information", "install_order": 0}, {"entry_id": "A-03", "component": "Label Printer", "section": "design_specification", "install_order": 0}], "design_specification_count": 2, "installation_instructions_count": 0, "system_information_count": 1, "missing_section": "installation_instructions"}
