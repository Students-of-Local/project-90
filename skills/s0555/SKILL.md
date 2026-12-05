---
name: s0555
description: Convert a field survey packet's GPS fixes to decimal-degree coordinates and tie each point to its remote-sensing scene.
---

# Identify Spatial Coordinates from Remote Sensing and GPS Data (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, no markdown fences, no prose:

{"points": [{"point_id": "...", "latitude": 0.0, "longitude": 0.0, "datum": "WGS84", "scene_id": "..."}]}

One entry per survey point, in the order given in the site table.

## Steps

1. Read the GPS log, the scene metadata and the site table.
2. For each point, take its degrees, arc-minutes and arc-seconds of latitude and longitude.
3. Convert: decimal = degrees + minutes/60 + seconds/3600.
4. Negate latitude if hemisphere is S. Negate longitude if hemisphere is W.
5. Copy the point_id and scene_id exactly as written, with original capitalization.
6. Copy the datum name (WGS84 or NAD83) as written in the packet.
7. Round latitude and longitude to 6 decimal places.

## Traps

- Do not wrap output in fences.
- Do not change the case of IDs. `pt-07` stays `pt-07`.
- A W longitude or S latitude is negative.
- Keep every digit when reading seconds.

## Examples

Input fragment: `PT-07, scene SCN-2291: 41 deg 15 min 22.5 sec N, 96 deg 2 min 10.8 sec W, WGS84`
Output: `{"point_id": "PT-07", "latitude": 41.256250, "longitude": -96.036333, "datum": "WGS84", "scene_id": "SCN-2291"}`
