---
name: s0346
description: Decide which network documentation entries to create, update or retire after an installation or change, and output one JSON object.
---

# Network Documentation Update (Project 90, <= 3B Tier)

Input: a change ticket, the current documentation register (hostname, IP, VLAN, revision) and a field work log (hostname, action, as-built IP, as-built VLAN).
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"change_ticket": "CHG-4471",
 "entries": [{"hostname": "SW-ACC-01", "doc_action": "update_entry", "fields_changed": "vlan"}],
 "entries_needing_work": 1,
 "topology_diagram_update": "not_required",
 "new_revision": 8}

## Steps

1. Copy the change ticket number exactly (keep prefix, dashes, capitals).
2. Read the current revision number from the register heading.
3. Make one entry per device in the work log, SAME ORDER, no device skipped. Copy each hostname character for character, with its original capitalization.
4. For each device find: action (work log), as-built IP and VLAN (work log), documented IP and VLAN (register row with the same hostname). No register row = the device is not documented.
5. Pick doc_action and fields_changed using the first rule that fits:
   - action removed AND device is in the register: `retire_entry`, fields_changed `all`.
   - action removed AND not in the register: `no_change`, `none`.
   - device not in the register (installed, reconfigured or inspected): `create_entry`, `all`.
   - in the register and BOTH IP and VLAN equal the as-built values: `no_change`, `none`.
   - in the register and only the IP differs: `update_entry`, `ip_address`.
   - in the register and only the VLAN differs: `update_entry`, `vlan`.
   - in the register and both differ: `update_entry`, `ip_address_and_vlan`.
   Compare the digits exactly. The action word alone never decides an update: "reconfigured" with identical values is `no_change`.
6. entries_needing_work = number of entries whose doc_action is NOT `no_change` (a whole number).
7. topology_diagram_update = `required` if at least one entry is `create_entry` or `retire_entry`; otherwise `not_required`. (Here "required" means a device was added or removed; an IP or VLAN edit alone does not need the diagram.)
8. new_revision = current revision + 1 if entries_needing_work is more than 0; otherwise the current revision unchanged. Write it as a plain number.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not reorder, merge or drop devices.
- Do not change hostname capitalization.
- Do not put a number in quotes: entries_needing_work and new_revision are plain numbers.
- Use only these words: create_entry, update_entry, retire_entry, no_change; all, none, ip_address, vlan, ip_address_and_vlan; required, not_required.

## Example

Input:
CHANGE TICKET CHG-4471   Site: Harbor Supply Co Annex
Documentation register, current revision 7
Host | IP | VLAN
SW-ACC-01 | 10.20.4.11 | 120
RTR-EDGE-09 | 10.20.0.9 | 10
SW-ACC-05 | 10.20.4.15 | 120
Field work log
SW-ACC-01 | reconfigured | 10.20.4.11 | VLAN 130
AP-LOBBY-02 | installed | 10.20.8.42 | VLAN 200
RTR-EDGE-09 | removed | - | -
SW-ACC-05 | inspected, no change made | 10.20.4.15 | VLAN 120

Reasoning: SW-ACC-01 listed, VLAN 120 vs 130 -> update vlan. AP-LOBBY-02 not listed -> create. RTR-EDGE-09 removed and listed -> retire. SW-ACC-05 same values -> no_change. Work = 3, a create exists so the diagram is required, revision 7 -> 8.

Output:
{"change_ticket": "CHG-4471", "entries": [{"hostname": "SW-ACC-01", "doc_action": "update_entry", "fields_changed": "vlan"}, {"hostname": "AP-LOBBY-02", "doc_action": "create_entry", "fields_changed": "all"}, {"hostname": "RTR-EDGE-09", "doc_action": "retire_entry", "fields_changed": "all"}, {"hostname": "SW-ACC-05", "doc_action": "no_change", "fields_changed": "none"}], "entries_needing_work": 3, "topology_diagram_update": "required", "new_revision": 8}
