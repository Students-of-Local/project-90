---
name: s0555
description: Identify spatial coordinates for a named plot from a GPS and remote sensing field log.
---

# Identify Spatial Coordinates (GPS and Remote Sensing)

## Output Format

Return ONLY a JSON object with exactly these keys, no fences, no prose:

{"plot_id": "<id>", "latitude": <number>, "longitude": <number>, "datum": "WGS84" or "NAD83", "source": "gps_fix" or "remote_sensing" or "averaged"}

## Steps

1. Find the plot named in the request.
2. Find the coordinate line for that plot in the log.
3. Copy latitude and longitude as decimal numbers, exactly as written.
4. Copy the datum exactly. If the log says WGS 84, use "WGS84". If it says NAD 83, use "NAD83".
5. Set source by the method named in the log: GPS fix or GPS reading -> "gps_fix"; remote sensing or satellite pass -> "remote_sensing"; mean of or averaged -> "averaged".
6. Do not round, convert, or invent values.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write degrees-minutes-seconds; use decimal degrees.
- Do not swap latitude and longitude.
- Do not use a plot other than the one requested.

## Examples

### Example 1
Input: Log line: "Plot P-14, GPS fix, WGS84, lat 41.235812 lon -93.614407." Request: coordinates for P-14.
Output: {"plot_id": "P-14", "latitude": 41.235812, "longitude": -93.614407, "datum": "WGS84", "source": "gps_fix"}

### Example 2
Input: Log line: "Plot K-03, remote sensing pass, NAD 83, lat 40.100200 lon -92.500100." Request: coordinates for K-03.
Output: {"plot_id": "K-03", "latitude": 40.1002, "longitude": -92.5001, "datum": "NAD83", "source": "remote_sensing"}
