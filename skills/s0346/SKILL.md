---
name: s0346
description: Turn a network install or change field sheet plus the existing network documentation into one JSON as-built documentation update (revision, sections to revise, one record per device).
---

# Network Documentation Create/Update (Project 90, <= 3B Tier)

You get a work order or field sheet (the devices as they are AFTER the work) and an excerpt of the
existing documentation (revision and device table, or none). You write the updated documentation as JSON.

## Output Format

One JSON object, no ``` fences, no extra words. Keys in this order:

{"change_ref":"...","document_title":"...","project_type":"...","doc_action":"...","new_revision":N,
"sections_to_revise":[...],
"entries":[{"hostname":"...","device_type":"...","mgmt_ip":"...","uplink_port":"...","vlan":N,
"entry_action":"...","changed_fields":[...],"doc_label":"..."}]}

## Steps

1. Copy `change_ref` (the CHG-/WO- number) and `document_title` character for character, keeping capitals.
2. `project_type`: "new_installation" if the order is a new installation / new site build;
   "change_to_existing" if it changes an installation already in service.
3. Find the existing documentation revision ("Rev 3" means 3; "none on file" means 0).
   - revision 0 -> `doc_action` = "create_new". Any other number -> "update_existing".
   - `new_revision` = existing revision + 1 (a plain number, no quotes).
4. Make one entry per device, in the order of the field sheet. Never skip or reorder devices.
   - `hostname`, `mgmt_ip`, `uplink_port`: copy from the FIELD SHEET (the after-work values), exactly.
   - `device_type`: one of switch, router, firewall, access_point (wireless access point = access_point).
   - `vlan`: the field sheet VLAN as a number ("VLAN 30" -> 30).
5. `entry_action`: use the FIRST rule that fits, from the top:
   1. field sheet status is decommissioned / removed from service -> "retire_entry"
   2. device has no row in the existing doc table ("not listed", missing) -> "add_entry"
   3. device is in the existing doc and at least one of IP, uplink port, VLAN differs -> "update_entry"
   4. everything is the same -> "keep_entry"
6. `changed_fields`: only for "update_entry". List each differing value, in this order:
   "mgmt_ip", "uplink_port", "vlan". Compare the field sheet to the existing doc row.
   For add_entry, retire_entry and keep_entry write [] .
7. `doc_label` (FIRST rule that fits):
   1. retire_entry -> "retired"
   2. test result is passed -> "as_built"
   3. test failed OR not tested -> "planned_unverified"
   ("as_built" only means the test passed. Not tested is NOT as_built.)
8. `sections_to_revise`: if doc_action is "create_new" write all four:
   ["device_inventory","ip_address_plan","vlan_table","port_map"].
   Otherwise include a section if its rule is true for any entry, and keep this order:
   - device_inventory: any add_entry or retire_entry
   - ip_address_plan: any add_entry, any retire_entry, or any update_entry with "mgmt_ip" in changed_fields
   - vlan_table: any add_entry, or any update_entry with "vlan" in changed_fields
   - port_map: any add_entry, any retire_entry, or any update_entry with "uplink_port" in changed_fields
   If no rule is true write [] .

## Traps (Do Not Do These)

- Do not copy IP, port or VLAN from the OLD documentation table; entries use the field sheet values.
  The old table is only for comparing.
- Do not change capitalization: `Gi1/0/12` stays `Gi1/0/12`, `Harbor Supply Co` stays `Harbor Supply Co`.
- `vlan` and `new_revision` are numbers, not strings.
- A device whose only difference is test result is "keep_entry" (or add/retire by the rules).
- Do not add keys, notes, or comments.

## Example 1 (change to existing installation)

Input:
```
CHANGE WORK ORDER CHG-20417 - Change to existing installation
Site: Harbor Supply Co Branch 4
Documentation: Harbor Supply Co Branch 4 Network Documentation, Rev 3 on file

FIELD SHEET (after work)
host       type                   IP          uplink    VLAN  status          test
brn4-sw01  switch                 10.4.0.11   Gi1/0/48  10    in service      passed
brn4-ap02  wireless access point  10.4.0.32   Gi1/0/12  30    in service      not tested
brn4-sw02  switch                 10.4.0.12   Gi1/0/47  10    decommissioned  not tested
brn4-fw01  firewall               10.4.0.1    Gi0/0     1     in service      passed

EXISTING DOC, Rev 3, device table
brn4-sw01  10.4.0.11  Gi1/0/48  VLAN 10
brn4-ap02  10.4.0.31  Gi1/0/12  VLAN 20
brn4-sw02  10.4.0.12  Gi1/0/47  VLAN 10
```
Output:
```
{"change_ref":"CHG-20417","document_title":"Harbor Supply Co Branch 4 Network Documentation","project_type":"change_to_existing","doc_action":"update_existing","new_revision":4,"sections_to_revise":["device_inventory","ip_address_plan","vlan_table","port_map"],"entries":[
{"hostname":"brn4-sw01","device_type":"switch","mgmt_ip":"10.4.0.11","uplink_port":"Gi1/0/48","vlan":10,"entry_action":"keep_entry","changed_fields":[],"doc_label":"as_built"},
{"hostname":"brn4-ap02","device_type":"access_point","mgmt_ip":"10.4.0.32","uplink_port":"Gi1/0/12","vlan":30,"entry_action":"update_entry","changed_fields":["mgmt_ip","vlan"],"doc_label":"planned_unverified"},
{"hostname":"brn4-sw02","device_type":"switch","mgmt_ip":"10.4.0.12","uplink_port":"Gi1/0/47","vlan":10,"entry_action":"retire_entry","changed_fields":[],"doc_label":"retired"},
{"hostname":"brn4-fw01","device_type":"firewall","mgmt_ip":"10.4.0.1","uplink_port":"Gi0/0","vlan":1,"entry_action":"add_entry","changed_fields":[],"doc_label":"as_built"}]}
```
(Output above is shown on several lines for reading; one line or several is fine.)

## Example 2 (new installation, no documentation yet)

Input:
```
WORK ORDER WO-77120 - New installation
Documentation: Linden Clinic Network Documentation - Rev 0 (none on file)
FIELD SHEET
lin-rtr01  router  192.168.50.1  Te0/0/1   VLAN 50  in service  passed
lin-sw01   switch  192.168.50.2  Gi1/0/24  VLAN 50  in service  failed
EXISTING DOC: none
```
Output:
```
{"change_ref":"WO-77120","document_title":"Linden Clinic Network Documentation","project_type":"new_installation","doc_action":"create_new","new_revision":1,"sections_to_revise":["device_inventory","ip_address_plan","vlan_table","port_map"],"entries":[
{"hostname":"lin-rtr01","device_type":"router","mgmt_ip":"192.168.50.1","uplink_port":"Te0/0/1","vlan":50,"entry_action":"add_entry","changed_fields":[],"doc_label":"as_built"},
{"hostname":"lin-sw01","device_type":"switch","mgmt_ip":"192.168.50.2","uplink_port":"Gi1/0/24","vlan":50,"entry_action":"add_entry","changed_fields":[],"doc_label":"planned_unverified"}]}
```

Before answering: same number of entries as devices on the field sheet, every string copied exactly,
and the JSON parses.
