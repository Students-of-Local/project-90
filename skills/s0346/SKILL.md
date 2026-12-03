---
name: s0346
description: Turn a network install/change ticket into a JSON documentation record (new document or revision, revision number, review date, one entry per device).
---

# Network Documentation Record (Project 90, <= 3B Tier)

Input: a change ticket or install work log. It has a site name, a ticket id,
a completion date, the documentation revision on file, and device lines
(hostname, type, management IP, what was done). There may be extra notes
(cable labels, comments, contacts). Ignore anything that is not a device line.

Output: ONE JSON object. No ``` fences. No text before or after.

## Output Format (keys in this order)

{"site": "...", "ticket_id": "...", "doc_mode": "...", "new_revision": 0,
 "review_due_date": "YYYY-MM-DD", "added_count": 0, "updated_count": 0,
 "retired_count": 0, "entries": [{"hostname": "...", "mgmt_ip": "...",
 "section": "...", "doc_action": "...", "diagram_change": false}]}

## Steps

1. Copy `site` and `ticket_id` character for character (keep capitals, e.g. `Harbor Supply Co`).
2. Find the completion date (YYYY-MM-DD) and the revision on file (`none` means 0).
3. For EACH device line, in the order written, make one entry:
   - `hostname` and `mgmt_ip`: copy exactly as written.
   - `section` from the device type (table A).
   - `doc_action` from what was done (table B).
   - `diagram_change`: true only when doc_action is `add_entry` or `retire_entry`; otherwise false.
4. Count: `added_count` = entries with add_entry, `updated_count` = update_entry,
   `retired_count` = retire_entry. (no_change entries are not counted.)
5. Let CHANGED = added + updated + retired. Pick `doc_mode`:
   - CHANGED is 0 -> `no_update_needed` (this is checked first, even if revision is 0)
   - else revision on file is 0 -> `new_document`
   - else -> `revision_update`
6. `new_revision`:
   - new_document -> 1
   - revision_update -> revision on file + 1
   - no_update_needed -> revision on file (unchanged)
7. `review_due_date` = completion date plus MONTHS (table C). Keep the day number;
   add the months to the month number (past 12: subtract 12 and add 1 to the year).
   If the day does not exist in that month, use the last day of that month
   (Feb has 28 days, or 29 in leap years 2028, 2032; Apr, Jun, Sep, Nov have 30).
8. Output the JSON. Check: one entry per device, same order, counts add up.

## Table A: section (by device type)

- router -> routing
- switch (L2 or L3 switch) -> switching
- firewall -> security
- access point / wireless AP -> wireless
- server / appliance -> servers

## Table B: doc_action (by what was done)

- installed / new install / racked and powered -> add_entry
- replaced / swapped / RMA swap -> update_entry
- reconfigured / config change / re-addressed -> update_entry
- removed / decommissioned / pulled from service -> retire_entry
- verified only / no change / inspected -> no_change

Note: "replaced" is NOT add_entry and NOT diagram_change; the device already
has a documentation entry, so it is only updated.

## Table C: months added for review_due_date

- new_document -> 3 months
- revision_update -> 6 months
- no_update_needed -> 6 months

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add explanations.
- Do not skip, merge, sort, or reorder devices. Removed and verified devices still get an entry.
- Do not change hostnames or IPs (no lowercase, no trimming of dashes).
- `new_revision` is a number, not a string. `diagram_change` is true/false, not a string.
- Do not count a no_change device in any count.
- Do not invent devices that are not in the ticket.

## Example 1 (revision on file)

Input:
CHANGE TICKET CHG-20417 - Site: Harbor Supply Co
Completed: 2026-03-14   Doc on file: rev 4
Work performed:
- SW-ACC-03 (L2 switch) 10.20.1.13 - replaced after port failure
- AP-WH-07 (access point) 10.20.5.27 - installed in warehouse
- FW-EDGE-01 (firewall) 10.20.0.1 - verified only
Note: patch panel PP-2 relabelled.

Reasoning: added 1, updated 1, retired 0, CHANGED 2, rev 4 -> revision_update,
new_revision 5, 2026-03-14 + 6 months = 2026-09-14.

Output:
{"site": "Harbor Supply Co", "ticket_id": "CHG-20417", "doc_mode": "revision_update", "new_revision": 5, "review_due_date": "2026-09-14", "added_count": 1, "updated_count": 1, "retired_count": 0, "entries": [{"hostname": "SW-ACC-03", "mgmt_ip": "10.20.1.13", "section": "switching", "doc_action": "update_entry", "diagram_change": false}, {"hostname": "AP-WH-07", "mgmt_ip": "10.20.5.27", "section": "wireless", "doc_action": "add_entry", "diagram_change": true}, {"hostname": "FW-EDGE-01", "mgmt_ip": "10.20.0.1", "section": "security", "doc_action": "no_change", "diagram_change": false}]}

## Example 2 (new installation, no document yet)

Input:
Ticket NET-881 / Site: Northgate Clinic / Completed 2025-11-30 / Doc on file: none
R-CORE-01  router  192.168.10.1  new install
SW-FLOOR-2  L2 switch  192.168.10.2  new install

Reasoning: added 2, CHANGED 2, revision 0 -> new_document, new_revision 1,
2025-11-30 + 3 months = 2026-02-30 which does not exist -> 2026-02-28.

Output:
{"site": "Northgate Clinic", "ticket_id": "NET-881", "doc_mode": "new_document", "new_revision": 1, "review_due_date": "2026-02-28", "added_count": 2, "updated_count": 0, "retired_count": 0, "entries": [{"hostname": "R-CORE-01", "mgmt_ip": "192.168.10.1", "section": "routing", "doc_action": "add_entry", "diagram_change": true}, {"hostname": "SW-FLOOR-2", "mgmt_ip": "192.168.10.2", "section": "switching", "doc_action": "add_entry", "diagram_change": true}]}
