---
name: s0555
description: Identify spatial coordinates from GPS and remote-sensing readings, output decimal-degree JSON.
---

# Identify Spatial Coordinates (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"points": [{"label": "<label>", "latitude": <number>, "longitude": <number>, "source": "gps" or "remote_sensing"}], "datum": "WGS84"}

## Steps

1. Find every measured point in the input. Each point has a label, a latitude, a longitude, and a source.
2. Copy the label exactly as written.
3. Copy latitude and longitude as decimal degrees. Round to 6 decimal places only if more digits are given.
4. Set source to "gps" if the input says GPS or receiver; set it to "remote_sensing" if it says remote sensing or imagery.
5. Set datum to "WGS84".
6. Output one entry per point, in the order the input lists them.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not swap latitude and longitude.
- Do not invent points or labels that are not in the input.
- Do not write numbers as strings.

## Examples

### Example 1
Input: Field check. Point A1 read by GPS receiver at lat 41.250000, lon -93.500000. Point B2 from remote sensing imagery at lat 41.260123, lon -93.512345.
Output:
{"points": [{"label": "A1", "latitude": 41.25, "longitude": -93.5, "source": "gps"}, {"label": "B2", "latitude": 41.260123, "longitude": -93.512345, "source": "remote_sensing"}], "datum": "WGS84"}
