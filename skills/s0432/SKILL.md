---
name: s0432
description: Extract the facts of a finished solar PV closeout record; a script builds the checklist.
---

# Solar Closeout Facts

Input: a closeout record of a finished solar installation. Output: ONE JSON object with exactly
8 fields, nothing else. No ``` fences, no explanation. Do NOT write a checklist: a script builds it.

## Output Format

{"project_id": "...", "site_name": "...", "purpose": "...", "system_kw": 0, "mount_type": "...", "inverter_type": "...", "battery": "...", "interconnection": "..."}

## Steps: find the 8 values

1. project_id: the text after `Project No.` / `Project #` / the code in the register row (like `SP-2291`).
   Copy it exactly, without the label and without any sentence-ending period. Ignore permit numbers and utility application numbers.
2. site_name: the site/customer name, copied character for character with its capital letters
   (`Harbor Supply Co`, `Willow Creek Elementary School`). No street address, no city.
   IMPORTANT: a period right after the name is the end of the sentence, not part of the name.
   `Site: Harbor Supply Co. DC nameplate ...` gives `Harbor Supply Co` (no final period).
   Never end site_name with a period. Keep hyphens and inner words (`Pine Ridge Cabin Co-op`).
3. purpose (what is REQUESTED, not what was installed; decide only from the request sentence):
   - `document_review`: ONLY paperwork / desk review is requested ("document review", "closeout paperwork review", "desk review").
   - `field_inspection`: ONLY on-site inspection is requested ("field inspection", "on-site inspection", "site walk").
   - `combined`: BOTH paperwork review AND site inspection are requested
     ("full closeout review and site inspection", "document review and field inspection").
   If the request names only one of the two, never answer combined.
4. system_kw: the DC size in kW as a plain JSON number, no unit, no quotes. Use the DC figure, never the AC one,
   even when the AC figure is written first. (`30 kW AC / 38.4 kW DC` gives 38.4; kWp and kWdc are DC.)
   If it has a comma, remove the comma and keep every digit: `1,250` becomes 1250, `233,000` becomes 233000
   (each comma stands for three more digits). `38.4` stays 38.4. `326.5` stays 326.5.
5. mount_type:
   - `rooftop`: roof-mounted, rooftop array, roof mount.
   - `ground`: ground-mounted, ground mount, fixed-tilt on grade.
   - `carport`: solar carport, carport canopy, parking canopy.
6. inverter_type:
   - `string`: string inverter(s).
   - `micro`: microinverter(s), module-level microinverter.
   - `central`: central inverter, skid-mounted central inverter.
7. battery:
   - `with_battery`: a battery / battery bank / battery storage / ESS is installed.
   - `no_battery`: the record says "no battery storage", "no ESS", "PV only". The word battery with "no" means no_battery.
8. interconnection:
   - `off_grid`: off-grid, stand-alone, no utility connection.
   - `grid_tied`: grid-tied, net metering, utility interconnection.

The values for purpose, mount_type, inverter_type, battery and interconnection must be exactly the words
above with underscores (`document_review`, not "document review"; `grid_tied`, not "grid-tied").

## Traps

- Do not wrap the output in ``` fences. Do not add notes. Do not add a checklist field.
- Do not copy a permit number into project_id.
- Do not keep a sentence-ending period on site_name or project_id.
- system_kw is a JSON number (no quotes, no comma, no "kW"). Take DC, not AC.
- Exactly these 8 keys, no others.
- Each enum value is chosen from what the record says about THAT field only.
- If the reply is rejected, a line starting with `FIX:` tells you what to change; fix it and answer again.

## Examples

### Example 1
Input:
CLOSEOUT RECORD - Project No. SP-2291 (Permit BP-88213)
Site: Willow Creek Elementary School, 14 Mill Rd
Array: 96 modules, roof-mounted, 38.4 kW DC / 30 kW AC. String inverters. No battery storage.
Grid-tied under net metering. Request: full closeout review and site inspection.
Output:
{"project_id": "SP-2291", "site_name": "Willow Creek Elementary School", "purpose": "combined", "system_kw": 38.4, "mount_type": "rooftop", "inverter_type": "string", "battery": "no_battery", "interconnection": "grid_tied"}

### Example 2
Input:
Project No. SP-4410 | Harbor Supply Co | solar carport canopy, 1,250 kW DC, microinverters,
energy storage system (ESS) installed, utility interconnection. Desk review of the closeout paperwork.
Output:
{"project_id": "SP-4410", "site_name": "Harbor Supply Co", "purpose": "document_review", "system_kw": 1250, "mount_type": "carport", "inverter_type": "micro", "battery": "with_battery", "interconnection": "grid_tied"}

### Example 3
Input:
Project # SP-3107. Customer: Pine Ridge Cabin Co-op. Ground-mounted array, 12 kW DC,
central inverter, battery bank installed. Stand-alone system, no utility connection.
Scope: on-site inspection only.
Output:
{"project_id": "SP-3107", "site_name": "Pine Ridge Cabin Co-op", "purpose": "field_inspection", "system_kw": 12, "mount_type": "ground", "inverter_type": "central", "battery": "with_battery", "interconnection": "off_grid"}

### Example 4 (period after the name is sentence punctuation)
Input:
Closeout record. Project No. SP-7629. Site: Harbor Supply Co. DC nameplate 233,000 kW, roof mount.
Inverter: skid-mounted central inverter. Storage: battery storage installed. Connection: off-grid.
Requested: on-site inspection.
Output:
{"project_id": "SP-7629", "site_name": "Harbor Supply Co", "purpose": "field_inspection", "system_kw": 233000, "mount_type": "rooftop", "inverter_type": "central", "battery": "with_battery", "interconnection": "off_grid"}

### Example 5 (AC figure first, paperwork only)
Input:
Project No. SP-5120. Site: Blue Heron Community Center. Inverter output 45 kW AC, array 52.8 kW DC,
ground mount, string inverters, PV only, net metering. Request: document review.
Output:
{"project_id": "SP-5120", "site_name": "Blue Heron Community Center", "purpose": "document_review", "system_kw": 52.8, "mount_type": "ground", "inverter_type": "string", "battery": "no_battery", "interconnection": "grid_tied"}
