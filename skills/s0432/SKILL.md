---
name: s0432
description: Build the ordered review/inspection checklist (item codes) for a completed solar PV installation from its closeout record.
---

# Solar Closeout Checklist (Project 90, <= 3B Tier)

Input: a closeout record of a finished solar installation. Output: ONE JSON object, nothing else.
No ``` fences, no explanation.

## Output Format

{"project_id": "...", "site_name": "...", "purpose": "...", "checklist": ["CODE", "CODE"]}

## Steps

1. Read the record and find 8 values.
   - project_id: the number after `Project No.` / `Project #`. Copy it exactly, without the label.
     Ignore permit numbers and utility application numbers.
   - site_name: the site/customer name, copied character for character with its capital letters
     (`Harbor Supply Co`). No street address, no city.
   - system_kw: the DC size in kW. If the size has a comma, drop it (`1,250` is 1250). Use DC, never AC.
   - mount_type: `rooftop` (roof-mounted, rooftop array), `ground` (ground-mounted, on grade),
     `carport` (solar carport, parking canopy).
   - inverter_type: `string` (string inverters), `micro` (microinverters), `central` (central inverter).
   - battery: `with_battery` if a battery/ESS was installed. `no_battery` if the record says
     "no battery storage", "no ESS" or "PV only". The word battery with "no" means no_battery.
   - interconnection: `off_grid` (off-grid, stand-alone, no utility connection). Otherwise `grid_tied`
     (grid-tied, net metering, utility interconnection).
   - purpose: `document_review` (paperwork / desk review only), `field_inspection` (on-site
     inspection / site walk only), `combined` (both are requested).
2. Go down the table from item 1 to item 22. Write a code ONLY if its rule is true AND its type is allowed:
   - purpose document_review: only type DOC (items 1-8).
   - purpose field_inspection: only type FIELD (items 9-22).
   - purpose combined: both types.
3. Keep table order. List each code once. Never add a code that is not in the table.
4. Output the JSON object.

## Table (code, type, rule)

| # | code | type | rule |
|---|------|------|------|
| 1 | PERMIT_FINAL_SIGNOFF | DOC | always |
| 2 | AS_BUILT_DRAWINGS | DOC | always |
| 3 | EQUIPMENT_DATASHEET_MATCH | DOC | always |
| 4 | UTILITY_PTO_LETTER | DOC | interconnection is grid_tied |
| 5 | STRUCTURAL_ENGINEER_LETTER | DOC | mount_type is ground or carport |
| 6 | ARC_FLASH_STUDY_REVIEW | DOC | system_kw is 25 or more (25 counts) |
| 7 | BATTERY_PERMIT_AND_SPEC_REVIEW | DOC | battery is with_battery |
| 8 | WARRANTY_AND_MANUAL_PACKET | DOC | always |
| 9 | MODULE_RACKING_TORQUE | FIELD | always |
| 10 | ROOF_FLASHING_SEALANT | FIELD | mount_type is rooftop |
| 11 | FIRE_SETBACK_PATHWAYS | FIELD | mount_type is rooftop |
| 12 | GROUND_FOUNDATION_FENCING | FIELD | mount_type is ground |
| 13 | CARPORT_FOOTING_CLEARANCE | FIELD | mount_type is carport |
| 14 | GROUNDING_BONDING_CONTINUITY | FIELD | always |
| 15 | STRING_VOC_IV_TEST | FIELD | inverter_type is string or central |
| 16 | MICROINVERTER_COMM_CHECK | FIELD | inverter_type is micro |
| 17 | RAPID_SHUTDOWN_TEST | FIELD | mount_type is rooftop or carport |
| 18 | INVERTER_COMMISSIONING | FIELD | always |
| 19 | BATTERY_INSTALL_VENTING | FIELD | battery is with_battery |
| 20 | LABELS_AND_SIGNAGE | FIELD | always |
| 21 | PRODUCTION_METER_CHECK | FIELD | system_kw is 25 or more (25 counts) |
| 22 | OFFGRID_AUTONOMY_TEST | FIELD | interconnection is off_grid |

## Traps (Do Not Do These)

- Do not wrap output in ``` fences. Do not add notes.
- purpose and checklist use the exact words above (`document_review`, not "document review").
- 25 kW is "25 or more": include items 6 and 21. 24.9 is not.
- Off-grid projects get item 22 and NOT item 4. Grid-tied projects get item 4 and NOT item 22.
- Ground projects do NOT get item 17. Carport gets 13 and 17, not 10, 11, 12.
- A "no battery" record gets no items 7 and 19.
- Do not copy the permit number into project_id.

## Examples

### Example 1
Input:
CLOSEOUT RECORD - Project No. SP-2291 (Permit BP-88213)
Site: Willow Creek Elementary School, 14 Mill Rd
Array: 96 modules, roof-mounted, 38.4 kW DC / 30 kW AC. String inverters. No battery storage.
Grid-tied under net metering. Request: full closeout review and site inspection.
Output:
{"project_id": "SP-2291", "site_name": "Willow Creek Elementary School", "purpose": "combined", "checklist": ["PERMIT_FINAL_SIGNOFF", "AS_BUILT_DRAWINGS", "EQUIPMENT_DATASHEET_MATCH", "UTILITY_PTO_LETTER", "ARC_FLASH_STUDY_REVIEW", "WARRANTY_AND_MANUAL_PACKET", "MODULE_RACKING_TORQUE", "ROOF_FLASHING_SEALANT", "FIRE_SETBACK_PATHWAYS", "GROUNDING_BONDING_CONTINUITY", "STRING_VOC_IV_TEST", "RAPID_SHUTDOWN_TEST", "INVERTER_COMMISSIONING", "LABELS_AND_SIGNAGE", "PRODUCTION_METER_CHECK"]}

### Example 2
Input:
Project # SP-3107. Customer: Pine Ridge Cabin Co-op. Ground-mounted array, 12 kW DC,
central inverter, battery bank installed. Stand-alone system, no utility connection.
Scope: on-site inspection only.
Output:
{"project_id": "SP-3107", "site_name": "Pine Ridge Cabin Co-op", "purpose": "field_inspection", "checklist": ["MODULE_RACKING_TORQUE", "GROUND_FOUNDATION_FENCING", "GROUNDING_BONDING_CONTINUITY", "STRING_VOC_IV_TEST", "INVERTER_COMMISSIONING", "BATTERY_INSTALL_VENTING", "LABELS_AND_SIGNAGE", "OFFGRID_AUTONOMY_TEST"]}

### Example 3
Input:
Project No. SP-4410 | Harbor Supply Co | solar carport canopy, 25 kW DC, microinverters,
energy storage system (ESS) installed, utility interconnection. Desk review of the closeout paperwork.
Output:
{"project_id": "SP-4410", "site_name": "Harbor Supply Co", "purpose": "document_review", "checklist": ["PERMIT_FINAL_SIGNOFF", "AS_BUILT_DRAWINGS", "EQUIPMENT_DATASHEET_MATCH", "UTILITY_PTO_LETTER", "STRUCTURAL_ENGINEER_LETTER", "ARC_FLASH_STUDY_REVIEW", "BATTERY_PERMIT_AND_SPEC_REVIEW", "WARRANTY_AND_MANUAL_PACKET"]}
