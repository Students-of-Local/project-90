---
name: s1346
description: Locate a tower site for work using mapping-software data from a work-order packet.
---

# Locate Tower Sites (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys in this order:
{"site_id": ..., "latitude": ..., "longitude": ..., "status": ..., "work_location": ..., "distance_km": ...}
No markdown fences, no prose.

## Steps

1. Find the tower site block: site_id, latitude, longitude, status.
2. Copy site_id exactly, with original capitalization (for example TX-4471).
3. Copy the work location name exactly, with original capitalization (for example Harbor Supply Co).
4. Copy latitude and longitude as decimal numbers.
5. Map status: "in service" or "active" -> active; "decommissioned" or "removed" -> decommissioned; "planned" or "proposed" -> planned.
6. Read the mapping distance in kilometres and round to 2 decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of site_id or the work location name.
- Do not recompute distance; use the mapping export value.
- Do not invent fields.

## Examples

### Example 1
Input:
Site TX-4471 is in service at 32.7851, -96.8041. Work location: Harbor Supply Co at 32.7790, -96.7950. Mapping software GeoRoute reports 1.2 km.
Output:
{"site_id": "TX-4471", "latitude": 32.7851, "longitude": -96.8041, "status": "active", "work_location": "Harbor Supply Co", "distance_km": 1.2}
