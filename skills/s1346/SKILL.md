---
name: s1346
description: Match tower work orders to sites in a mapping-software export, assign crew zones from coordinates, and output a JSON dispatch list.
---

# Locate Tower Work Sites (Project 90, <= 3B Tier)

Input: a dispatch packet with (a) a numbered list of work orders and (b) a mapping-software site export table with zone dividing lines.
Output: ONE JSON object. No ``` fences. No extra words.

## Output Format

{"sites":[{"site_id":"TWR-0101","order_line":1,"zone":"northwest","action":"dispatch"}],"unlocated_orders":0}

- "sites" has ONE entry for EVERY row of the site export table, in the same order as the table.
- site_id: copy character for character (keep capitals, dash and digits).
- order_line: a whole number (not text).
- zone: one of northeast, northwest, southeast, southwest.
- action: one of dispatch, hold_inactive, no_order.
- unlocated_orders: a whole number.

## Steps

1. Number the work orders 1, 2, 3 ... in the order listed. Note each one's tower name and county.
2. For each site row in the export, find order_line:
   - Look for a work order with the SAME tower name AND the SAME county (capitals do not matter).
   - Same name but different county is NOT a match.
   - If several match, use the lowest line number. If none match, order_line = 0.
3. For each site row, find zone from the two dividing lines in the export header:
   - Latitude >= dividing latitude: "north". Otherwise "south". Exactly equal counts as north.
   - Longitude >= dividing longitude: "east". Otherwise "west". Exactly equal counts as east.
   - Longitudes are negative. A number closer to zero is BIGGER: -88.290 is bigger than -88.400 (east). -88.512 is smaller than -88.400 (west).
   - zone = north/south word followed by east/west word, e.g. "northwest".
4. For each site row, find action:
   - order_line is 0: "no_order".
   - order_line > 0 and status is Active / In service: "dispatch".
   - order_line > 0 and status is anything else (Decommissioned, Dismantled, Planned, Not yet built): "hold_inactive".
5. unlocated_orders = how many work orders match NO site row at all (by name and county, any status).
6. Write the JSON. Check that the number of entries equals the number of site rows.

## Traps (Do Not Do These)

- Do not match by name only. County must match too.
- Do not drop sites that have no order. Every site row gets an entry.
- Do not put work order numbers (WO-...) in site_id. Use the site ID (TWR-...).
- Do not write numbers in quotes.
- Do not mix up west and east: for negative numbers closer to zero is east.
- Do not wrap the output in ``` fences.

## Example

Input:
DISPATCH PACKET 14
Work orders
1. WO-7731 Harbor Ridge Tower, Calloway County
2. WO-7732 Pine Gap Tower, Dent County
3. WO-7733 Mill Creek Tower, Dent County
Map export (crew zone lines: north at lat >= 41.250, east at lon >= -88.400)
ID | Name | County | Lat | Lon | Status
TWR-0101 | Harbor Ridge Tower | Calloway County | 41.302 | -88.512 | Active
TWR-0102 | Pine Gap Tower | Calloway County | 41.118 | -88.290 | Active
TWR-0103 | Pine Gap Tower | Dent County | 41.205 | -88.371 | Decommissioned
TWR-0104 | Ash Hollow Tower | Dent County | 41.250 | -88.400 | Active

Reasoning:
- TWR-0101: matches line 1. 41.302 >= 41.250 north. -88.512 < -88.400 west. Active: dispatch.
- TWR-0102: Pine Gap Tower but Calloway County; line 2 is Dent County, no match, 0. 41.118 south. -88.290 >= -88.400 east. no_order.
- TWR-0103: matches line 2. 41.205 south. -88.371 >= -88.400 east. Decommissioned: hold_inactive.
- TWR-0104: no order, 0. 41.250 equal, north. -88.400 equal, east. no_order.
- Mill Creek Tower, Dent County matches no site: unlocated_orders = 1.

Output:
{"sites":[{"site_id":"TWR-0101","order_line":1,"zone":"northwest","action":"dispatch"},{"site_id":"TWR-0102","order_line":0,"zone":"southeast","action":"no_order"},{"site_id":"TWR-0103","order_line":2,"zone":"southeast","action":"hold_inactive"},{"site_id":"TWR-0104","order_line":0,"zone":"northeast","action":"no_order"}],"unlocated_orders":1}
