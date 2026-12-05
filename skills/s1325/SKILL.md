---
name: s1325
description: Verify an equipment database extract against a field walk-through sheet and return one decision per asset tag, counts, and an overall database status as JSON.
---

# Database Verification (Project 90, <= 3B Tier)

You compare what the database says about each telecom asset with what the technician found in the field.

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words.

{"results":[{"asset_tag":"<tag>","decision":"<decision>"}],"verified_count":<int>,"exception_count":<int>,"database_status":"<clean|needs_correction>"}

- `results` has one entry per asset tag, in the SAME order as the database extract.
- Copy `asset_tag` character for character (keep capitals, dashes, digits).

## Decision values (exact rules)

- `verified` : the record is correct (see rules 1 and 4 below).
- `serial_mismatch` : unit read, active, location matches, serial differs.
- `location_mismatch` : unit read, active, serial matches, location differs.
- `both_mismatch` : unit read, active, serial differs AND location differs.
- `missing_in_field` : database says active, but the unit was NOT found.
- `retired_but_present` : database says retired (decommissioned), but the unit WAS found and read.

Note: `verified` also covers a retired record whose unit was not found. The database is right there.

## Steps

1. For each asset tag in the database extract, collect 6 values: DB serial, DB location, DB status (in service/active = active; retired/decommissioned = retired), and from the field sheet: found or not found, serial read, location found.
2. Apply these rules in this order and stop at the first that fits:
   1. Not found on site and DB status active: `missing_in_field`.
   2. Not found on site and DB status retired: `verified`.
   3. Found and read and DB status retired: `retired_but_present`.
   4. Found and DB status active: compare serials and locations.
      - Compare IGNORING upper/lower case only (`ft4821a` equals `FT4821A`). Every other character must match exactly: a different digit, letter, dash or number means different.
      - Both same: `verified`. Only serial differs: `serial_mismatch`. Only location differs: `location_mismatch`. Both differ: `both_mismatch`.
3. Count the decisions: `verified_count` = number of `verified`. `exception_count` = all other decisions. The two counts add up to the number of tags.
4. `database_status` = `clean` if exception_count is 0, else `needs_correction`.
5. Re-read your JSON: same number of results as tags, same order, valid JSON.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not skip, reorder, merge or add asset tags.
- Do not call a serial a match when one digit differs (`ZX99014` vs `ZX99041` is different).
- Do not treat a missing retired unit as an exception.
- Do not compare the location when the unit was not found or the record is retired.
- Do not change the capitalization of tags.

## Examples

### Example 1
Input:
Central Office Audit - Harbor Supply Co hub
DATABASE EXTRACT (tag | serial | location | status)
NID-0412 | FT4821A | R12-U07 | in service
ONT-7731 | ZX99014 | Cabinet North Annex | in service
MUX-0090 | QA55120 | R03-U02 | in service
RTR-3305 | LM20877 | R05-U11 | retired
SW-1180 | PK77310 | R08-U04 | in service
FIELD SHEET
NID-0412: label read ft4821a at R12-U07
ONT-7731: label read ZX99041 at Cabinet North Annex
MUX-0090: not found on site
RTR-3305: not found on site
SW-1180: label read PK77310 at R09-U04

Thinking: NID-0412 same ignoring case, same place: verified. ONT-7731 serial digits swapped: serial_mismatch. MUX-0090 active, not found: missing_in_field. RTR-3305 retired, not found: verified. SW-1180 R08 vs R09: location_mismatch. Verified 2, exceptions 3.

Output:
{"results":[{"asset_tag":"NID-0412","decision":"verified"},{"asset_tag":"ONT-7731","decision":"serial_mismatch"},{"asset_tag":"MUX-0090","decision":"missing_in_field"},{"asset_tag":"RTR-3305","decision":"verified"},{"asset_tag":"SW-1180","decision":"location_mismatch"}],"verified_count":2,"exception_count":3,"database_status":"needs_correction"}

### Example 2
Input:
DATABASE EXTRACT
ONT-5521 | AB1000 | R01-U01 | decommissioned
NID-0777 | CD2000 | R02-U02 | active
FIELD SHEET
ONT-5521: found and read AB1000 at R01-U01
NID-0777: found and read CD2001 at R02-U03

Thinking: ONT-5521 is retired but was found: retired_but_present. NID-0777 serial and location both differ: both_mismatch.

Output:
{"results":[{"asset_tag":"ONT-5521","decision":"retired_but_present"},{"asset_tag":"NID-0777","decision":"both_mismatch"}],"verified_count":0,"exception_count":2,"database_status":"needs_correction"}

### Example 3
Input:
DATABASE EXTRACT
NID-0100 | KL3300 | R04-U09 | active
FIELD SHEET
NID-0100: label read KL3300 at r04-u09

Output:
{"results":[{"asset_tag":"NID-0100","decision":"verified"}],"verified_count":1,"exception_count":0,"database_status":"clean"}
