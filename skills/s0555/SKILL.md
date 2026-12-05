---
name: s0555
description: Identify spatial coordinates of imagery-flagged field zones from an image world file and a handheld GPS log, compare them, and report one JSON object.
---

# Identify Spatial Coordinates from Remote Sensing + GPS (Project 90, <= 3B Tier)

Input: a scouting packet with (1) an image world file (6 numbers), (2) a table of zones
with pixel boxes (col/row), (3) a handheld GPS log per zone (degrees, decimal minutes,
N/S/E/W, fix quality), (4) an acceptance tolerance in degrees.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"site_name": "<copy>", "image_id": "<copy>", "zones": [
  {"zone_id": "<copy>", "image_lat": 0.0, "image_lon": 0.0, "gps_lat": 0.0,
   "gps_lon": 0.0, "max_offset_deg": 0.0, "status": "confirmed"}
]}

One entry per zone, in the same order as the input. Numbers have 6 decimals.
Copy site_name, image_id and every zone_id character for character, keeping capitals
and spaces (`Harbor Supply Co Test Plot`, `Low NDVI 2`).

## Steps

1. World file lines: line 1 = A (pixel width, positive). Lines 2 and 3 are 0, ignore.
   Line 4 = E (pixel height, NEGATIVE). Line 5 = C (longitude of pixel col 0,row 0).
   Line 6 = F (latitude of pixel col 0,row 0).
2. For each zone find the box centre:
   col_c = (col_min + col_max) / 2     row_c = (row_min + row_max) / 2
   (the centre may end in .5, keep it).
3. Image coordinates (keep the signs, E is negative so latitude goes down as rows grow):
   image_lon = C + A * col_c
   image_lat = F + E * row_c
4. GPS coordinates from the log (degrees + minutes/60):
   gps_lat = lat_deg + lat_min / 60      gps_lon = lon_deg + lon_min / 60
   Round to 6 decimals (5 or more in the 7th decimal rounds up).
   Sign: S makes the latitude negative. W makes the longitude negative. N and E stay positive.
5. max_offset_deg = the larger of |image_lat - gps_lat| and |image_lon - gps_lon|, 6 decimals.
6. status (check in this order, exact rules):
   - `unusable_fix`: the fix quality is `no fix` / invalid. Use this even if the numbers agree.
   - `confirmed`: fix is valid AND max_offset_deg is LESS THAN OR EQUAL TO the tolerance
     (equal counts as confirmed).
   - `offset`: fix is valid AND max_offset_deg is GREATER than the tolerance.
   Any valid fix (GPS, DGPS, RTK fixed, RTK float) counts as valid.
7. Write the JSON. Every zone has all 7 keys. Numbers are plain numbers, not strings.

## Traps (Do Not Do These)

- Do not forget the minus sign for west longitudes and south latitudes (also on gps_*).
- Do not add E as positive: E is negative in the world file, so row 70 means latitude F - 70*|E|.
- Do not divide minutes by 100. Divide by 60.
- Do not use the corner of the box: use the centre (min + max) / 2.
- Do not skip or reorder zones. Do not drop zones with a bad fix.
- Do not wrap in ``` fences or add commentary.

## Worked Example

Input:
Site: Miller Creek Farm   Image: UAV_0612_B4
World file (UAV_0612_B4.tfw):
0.00002
0.0
0.0
-0.00002
-93.612000
42.034500
Acceptance tolerance: 0.0003 deg
NDVI stress zones (col_min-col_max, row_min-row_max):
Z1 cols 100-140 rows 50-90
Z2 cols 300-320 rows 200-260
Z3 cols 50-70 rows 280-300
Handheld log:
Z1  N 42 deg 01.9860'  W 093 deg 36.5772'  RTK fixed
Z2  N 42 deg 01.9200'  W 093 deg 36.3480'  DGPS
Z3  N 42 deg 01.7000'  W 093 deg 36.3000'  no fix

Work:
Z1: col_c=120, row_c=70. image_lon=-93.612+0.00002*120=-93.609600.
image_lat=42.0345-0.00002*70=42.033100.
gps_lat=42+1.986/60=42.033100. gps_lon=-(93+36.5772/60)=-93.609620.
offset=max(0,0.000020)=0.000020 -> confirmed.
Z2: col_c=310, row_c=230. image_lon=-93.605800, image_lat=42.029900.
gps_lat=42+1.92/60=42.032000. gps_lon=-(93+36.348/60)=-93.605800.
offset=max(0.002100,0)=0.002100 > 0.0003 -> offset.
Z3: col_c=60, row_c=290. image_lon=-93.610800, image_lat=42.028700.
gps_lat=42+1.7/60=42.028333. gps_lon=-93.605000. offset=0.005800. Fix is no fix -> unusable_fix.

Output:
{"site_name": "Miller Creek Farm", "image_id": "UAV_0612_B4", "zones": [{"zone_id": "Z1", "image_lat": 42.0331, "image_lon": -93.6096, "gps_lat": 42.0331, "gps_lon": -93.60962, "max_offset_deg": 0.00002, "status": "confirmed"}, {"zone_id": "Z2", "image_lat": 42.0299, "image_lon": -93.6058, "gps_lat": 42.032, "gps_lon": -93.6058, "max_offset_deg": 0.0021, "status": "offset"}, {"zone_id": "Z3", "image_lat": 42.0287, "image_lon": -93.6108, "gps_lat": 42.028333, "gps_lon": -93.605, "max_offset_deg": 0.0058, "status": "unusable_fix"}]}

## Southern / eastern example (hemisphere check)

World file C=148.250000, F=-34.800000, A=0.00005, E=-0.00005. Zone `Low NDVI 1` cols 10-25,
rows 40-61 -> col_c=17.5, row_c=50.5. image_lon=148.25+0.00005*17.5=148.250875.
image_lat=-34.8-0.00005*50.5=-34.802525. Log: S 34 deg 47.8' E 148 deg 15.0' -> gps_lat=-(34+47.8/60)=-34.796667,
gps_lon=148.25. Latitude is negative, longitude is positive.
