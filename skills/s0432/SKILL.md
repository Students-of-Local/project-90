---
name: s0432
description: Build a solar installation review or inspection checklist (closed item codes plus counts) from a project closeout packet, as one JSON object.
---

# Solar Closeout Checklist (Project 90, <= 3B Tier)

Input: a closeout packet / as-built sheet for a finished solar project.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"project_name": "...", "permit_number": "...", "checklist_type": "...", "sample_module_count": N, "circuit_test_count": N, "items": ["CODE", "CODE"], "item_count": N}

## Steps

1. Copy project_name and permit_number character for character (keep capital letters, dashes, digits). Permit: no label like `Permit No.`.
2. Read these facts from the packet:
   - review: `internal_review` = internal / QA / pre-handoff review. `jurisdiction_inspection` = inspection by the AHJ, building department or city.
   - mount: roof_mount, ground_mount, carport.
   - roof material: composition_shingle (asphalt shingle), tile, standing_seam_metal, flat_membrane (TPO/EPDM/flat), no_roof.
   - inverter: string_inverter, microinverter, central_inverter.
   - battery: none, ac_coupled, dc_coupled.
   - interconnection: net_metered (exports) or zero_export (export limiting).
   - occupancy: residential or commercial.
   - PTO: received, or pending (not yet issued).
   - monitoring: installed or not.
   - system kW, module count, circuit count (strings, or branch circuits for micros).
3. checklist_type = the review value (`internal_review` or `jurisdiction_inspection`).
4. circuit_test_count = the circuit count, as written (a plain number).
5. sample_module_count = module count / 10, rounded UP; if that is under 5 use 5; never above the module count. Example: 92 -> 10; 58 -> 6; 21 -> 5; 3 modules -> 3.
6. items: go down the table IN ORDER. Write the code when its rule is true. Skip it otherwise. Never repeat a code.
7. item_count = how many codes are in items.

## Item table (order matters)

R = only when review is internal_review. I = only when review is jurisdiction_inspection. ALL = both.

| Code | Include when |
|---|---|
| DOC_AS_BUILT | R |
| DOC_COMMISSION | R |
| DOC_WARRANTY | R |
| DOC_PTO_LETTER | R and PTO received |
| DOC_PTO_PENDING | R and PTO pending |
| DOC_MONITORING | R and monitoring installed |
| DOC_HANDOFF | R |
| INSP_PERMIT_ONSITE | I |
| MOD_MATCH_PLANS | ALL |
| MOD_TORQUE | ALL |
| ROOF_ATTACH | roof_mount |
| ROOF_FLASHING | roof_mount AND composition_shingle |
| ROOF_TILE | roof_mount AND tile |
| ROOF_SEAM_CLAMP | roof_mount AND standing_seam_metal |
| ROOF_MEMBRANE | roof_mount AND flat_membrane |
| FIRE_SETBACK | roof_mount |
| GND_FOUNDATION | ground_mount |
| GND_DRAINAGE | ground_mount |
| CARPORT_STRUCT | carport |
| CARPORT_CLEARANCE | carport |
| WIRE_MGMT | ALL |
| GROUNDING | ALL |
| STRING_TEST | string_inverter or central_inverter |
| BRANCH_CIRCUIT | microinverter |
| INVERTER_INSTALL | ALL |
| RAPID_SHUTDOWN | roof_mount or carport (NOT ground_mount) |
| LABELS_PV | ALL |
| AC_DISCONNECT | ALL |
| METER_NET | net_metered |
| ZERO_EXPORT | zero_export |
| BATT_INSTALL | battery is ac_coupled or dc_coupled |
| BATT_DC_SETTINGS | dc_coupled |
| BATT_AC_BACKUP | ac_coupled |
| COMM_SLD_ARCFLASH | commercial |
| LARGE_PROTECTION | system kW is 25 or more (exactly 25 counts; 24.9 does not) |
| SITE_CLEANUP | ALL |

## Traps (Do Not Do These)

- Do not add codes that are not in the table. Do not reorder them.
- A carport is NOT a roof: no ROOF_ codes, but it DOES get RAPID_SHUTDOWN.
- A roof code needs roof_mount. If the array is ground-mounted, no ROOF_ codes even if a roof is mentioned.
- Roof material picks exactly one of the four material codes (plus ROOF_ATTACH and FIRE_SETBACK).
- Counts are plain numbers, not strings: 10, not "10".
- Do not put the document header words or labels in project_name.

## Example 1

Input (packet): CLOSEOUT PACKET. Project: Willow Creek Clinic Rooftop PV. Permit No.: BP-2291-47. Requested: AHJ final inspection by city building department. Array on flat TPO roof, ballasted racks. Commercial clinic. 36.5 kW DC, 92 modules, 6 strings into string inverters. No battery storage. Net metered. PTO letter received. Monitoring installed.

Output:
{"project_name": "Willow Creek Clinic Rooftop PV", "permit_number": "BP-2291-47", "checklist_type": "jurisdiction_inspection", "sample_module_count": 10, "circuit_test_count": 6, "items": ["INSP_PERMIT_ONSITE", "MOD_MATCH_PLANS", "MOD_TORQUE", "ROOF_ATTACH", "ROOF_MEMBRANE", "FIRE_SETBACK", "WIRE_MGMT", "GROUNDING", "STRING_TEST", "INVERTER_INSTALL", "RAPID_SHUTDOWN", "LABELS_PV", "AC_DISCONNECT", "METER_NET", "COMM_SLD_ARCFLASH", "LARGE_PROTECTION", "SITE_CLEANUP"], "item_count": 17}

## Example 2

Input (packet): Harbor Supply Co Carport Array, permit EL-55012. Internal pre-handoff QA review. Solar carport over the staff lot, no roof surface involved. 58 modules, 24.8 kW DC, microinverters on 4 branch circuits. DC-coupled battery. Zero export. Warehouse customer. PTO pending. No monitoring.

Output:
{"project_name": "Harbor Supply Co Carport Array", "permit_number": "EL-55012", "checklist_type": "internal_review", "sample_module_count": 6, "circuit_test_count": 4, "items": ["DOC_AS_BUILT", "DOC_COMMISSION", "DOC_WARRANTY", "DOC_PTO_PENDING", "DOC_HANDOFF", "MOD_MATCH_PLANS", "MOD_TORQUE", "CARPORT_STRUCT", "CARPORT_CLEARANCE", "WIRE_MGMT", "GROUNDING", "BRANCH_CIRCUIT", "INVERTER_INSTALL", "RAPID_SHUTDOWN", "LABELS_PV", "AC_DISCONNECT", "ZERO_EXPORT", "BATT_INSTALL", "BATT_DC_SETTINGS", "COMM_SLD_ARCFLASH", "SITE_CLEANUP"], "item_count": 21}
