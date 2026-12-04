---
name: s0346
description: Turn a network change ticket and device work log into a JSON documentation plan (pages to create, update or retire, sections to edit, dates, counts).
---

# Network Installation/Change Documentation Plan (Project 90, <= 3B Tier)

Input: a change ticket with a site name, ticket number, change date, project type and a device work log (one row per device: hostname, role, IP, work done, documentation status).
Output: ONE JSON object. No ``` fences, no extra words.

## Output skeleton

{"change_ref": "", "site_name": "", "document_type": "", "revision_date": "", "next_review_date": "", "devices": [{"hostname": "", "ip_address": "", "doc_action": "", "sections": []}], "pages_to_create": 0, "pages_to_update": 0, "diagram_update": ""}

## Steps (in order)

1. Copy `change_ref` (like `CHG-20417`) and `site_name` (like `Harbor Supply Co Branch 2`) character for character, same capitalization.
2. `document_type`: ticket says new installation -> `installation_record`. Ticket says change to existing installation -> `change_record`.
3. `revision_date` = the change date, written YYYY-MM-DD.
4. `next_review_date` = day 01 of the month 3 months after the change month. Add 3 to the month number; if it passes 12, subtract 12 and add 1 to the year. Day is always 01.
   - 2026-03-14 -> 2026-06-01. 2025-11-03 -> 2026-02-01. 2025-10-30 -> 2026-01-01.
5. `devices`: one object per work-log row, SAME ORDER as the input. Copy `hostname` and `ip_address` exactly (keep upper/lower case).
6. For each device pick `doc_action` using work done + documentation status:
   - work = no change / unchanged -> `no_action`
   - work = removed / decommissioned and page exists -> `mark_decommissioned`
   - work = removed / decommissioned and NO page -> `no_action`
   - work = installed, reconfigured or replaced and page exists ("existing page", "page on file") -> `update_page`
   - work = installed, reconfigured or replaced and no page ("no page", "not yet documented") -> `create_page`
   Note: `create_page` and `update_page` follow the PAGE status, not the project type.
7. `sections` for the device (write in this exact order):
   - doc_action `no_action` -> `[]`
   - work installed -> ["hardware_inventory", "ip_addressing", "vlan_assignment", "topology_diagram"]
   - work reconfigured -> ["ip_addressing", "vlan_assignment", "config_backup"]
   - work replaced -> ["hardware_inventory", "config_backup"]
   - work removed (with page) -> ["hardware_inventory", "topology_diagram"]
   - Then, if the role is firewall and doc_action is not `no_action`, add "firewall_rules" at the END of the list.
8. `pages_to_create` = number of devices with `create_page`.
9. `pages_to_update` = number of devices with `update_page` PLUS number with `mark_decommissioned`.
10. `diagram_update` = "yes" if any device's sections contain "topology_diagram", else "no".
11. Re-read: counts match the devices list, order matches the input, no extra keys.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not change hostname or IP text (no lowercasing, no added mask like /24).
- Do not drop devices marked no change; they appear with `no_action` and `[]`.
- A removed device with no page is `no_action`, not `mark_decommissioned`.
- `mark_decommissioned` counts toward `pages_to_update`, not `pages_to_create`.
- The new-installation project type does NOT force `create_page`; check each device's page status.
- Do not invent section names; use only the six listed.

## Example

Input:
CHANGE TICKET CHG-20417
Site: Harbor Supply Co Branch 2
Change date: 2026-03-14
Scope: change to existing installation

Device work log
HSC-FW-01 | firewall | 10.20.0.1 | replaced | existing page
HSC-SW-07 | switch | 10.20.0.17 | installed | no page
HSC-AP-03 | access point | 10.20.0.43 | removed | existing page
HSC-RT-02 | router | 10.20.0.2 | no change | existing page

Output:
{"change_ref": "CHG-20417", "site_name": "Harbor Supply Co Branch 2", "document_type": "change_record", "revision_date": "2026-03-14", "next_review_date": "2026-06-01", "devices": [{"hostname": "HSC-FW-01", "ip_address": "10.20.0.1", "doc_action": "update_page", "sections": ["hardware_inventory", "config_backup", "firewall_rules"]}, {"hostname": "HSC-SW-07", "ip_address": "10.20.0.17", "doc_action": "create_page", "sections": ["hardware_inventory", "ip_addressing", "vlan_assignment", "topology_diagram"]}, {"hostname": "HSC-AP-03", "ip_address": "10.20.0.43", "doc_action": "mark_decommissioned", "sections": ["hardware_inventory", "topology_diagram"]}, {"hostname": "HSC-RT-02", "ip_address": "10.20.0.2", "doc_action": "no_action", "sections": []}], "pages_to_create": 1, "pages_to_update": 2, "diagram_update": "yes"}

Why: update count = 1 update_page (firewall) + 1 mark_decommissioned (access point) = 2. The switch has no page, so it is create_page even though the ticket is a change.
