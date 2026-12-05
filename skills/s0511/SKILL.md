---
name: s0511-map-job-sheet
description: Turn a GIS map revision job sheet (scale change, route length, station coordinates, elevations, contour interval) into one exact JSON answer.
---

# Map Job Sheet to JSON (Project 90, <= 3B Tier)

## Output Format

Reply with ONE raw JSON object. No ``` fences, no words before or after. Keys in this order:

{"map_title":"<copy>","scale_change":"enlarge|reduce|same","route_length_new_mm":0,"route_ground_m":0,"profile_axis_bottom_m":0,"profile_axis_top_m":0,"stations":[{"name":"<copy>","utm_zone":0,"latitude_band":"T","contour_class":"index|intermediate|between","rise_from_previous_m":0}]}

One stations entry per station, in the same order as the job sheet. All numbers are whole numbers (no quotes, no decimals, no commas).

## Steps

1. map_title: copy the title character for character (keep capitals and spaces).
2. Find OLD (existing sheet scale 1:OLD) and NEW (reissue scale 1:NEW). Use digits only: 24,000 becomes 24000 (keep every digit).
3. scale_change (the rule is about the denominator, not the everyday word):
   - NEW smaller than OLD: "enlarge"
   - NEW larger than OLD: "reduce"
   - NEW equal to OLD: "same"
4. route_length_new_mm = route_mm x OLD / NEW. Round to the nearest whole number; exactly .5 rounds up.
5. route_ground_m = route_mm x OLD / 1000. Same rounding. (1 mm on a 1:OLD map is OLD/1000 metres.)
6. CI = contour interval in metres.
   - profile_axis_bottom_m = lowest station elevation rounded DOWN to a multiple of CI (if it already is a multiple, keep it).
   - profile_axis_top_m = the next multiple of CI strictly ABOVE the highest elevation (if the highest is already a multiple, add CI).
7. For each station, in sheet order:
   - name: copy exactly.
   - utm_zone (minutes are ignored, degrees only):
     West longitude: (179 - lon_deg) / 6, drop the fraction, add 1.
     East longitude: (180 + lon_deg) / 6, drop the fraction, add 1.
   - latitude_band: k = lat_deg / 8, drop the fraction. Pick letter number k (start at 0):
     North: k=0 N, 1 P, 2 Q, 3 R, 4 S, 5 T, 6 U, 7 V, 8 W, 9 X
     South: k=0 M, 1 L, 2 K, 3 J, 4 H, 5 G, 6 F, 7 E, 8 D, 9 C
   - contour_class: r = elevation remainder when divided by CI.
     r is not 0: "between" (the station does not sit on a contour line).
     r is 0 and elevation divided by (5 x CI) has remainder 0: "index".
     r is 0 but not that: "intermediate".
   - rise_from_previous_m: first station 0. Others: this elevation minus the previous station elevation (negative when it goes down, write like -135).
8. Re-read your JSON once: same station count and order as the sheet, no missing key.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not change the case of names: Camp Ridge Gauge stays Camp Ridge Gauge.
- Do not use the 1: prefix or commas inside numbers.
- "enlarge" does NOT mean the number NEW is bigger. Smaller denominator = enlarge.
- Do not sort or drop stations.
- Do not use minutes for the zone or the band; do not invent keys.

## Example 1

Input:
MAP REVISION JOB SHEET
Title: Alder Creek Trail Map
Existing sheet scale 1:24000, reissue at 1:50000
Contour interval 20 m
Trail route measured on existing sheet: 125 mm
Stations (lon | lat | elevation):
Camp Ridge Gauge | 118 deg 30 min W | 46 deg 15 min N | 1240 m
Alder Ford | 118 deg 12 min W | 46 deg 9 min N | 1105 m
Pine Saddle | 117 deg 58 min W | 46 deg 2 min N | 1300 m

Work: OLD 24000, NEW 50000 so NEW is larger: reduce. 125 x 24000 / 50000 = 60. Ground 125 x 24000 / 1000 = 3000. Lowest 1105 rounds down to 1100. Highest 1300 is a multiple of 20, so top is 1320.
Zones: (179-118)/6 = 10 so 10+1 = 11; (179-117)/6 = 10 so 11. Band: 46/8 = 5 so north letter 5 = T.
Camp Ridge Gauge 1240: remainder 0 for 20; 1240/100 has remainder 40 so intermediate. Alder Ford 1105: remainder 5 so between. Pine Saddle 1300: 1300/100 remainder 0 so index.

Output:
{"map_title":"Alder Creek Trail Map","scale_change":"reduce","route_length_new_mm":60,"route_ground_m":3000,"profile_axis_bottom_m":1100,"profile_axis_top_m":1320,"stations":[{"name":"Camp Ridge Gauge","utm_zone":11,"latitude_band":"T","contour_class":"intermediate","rise_from_previous_m":0},{"name":"Alder Ford","utm_zone":11,"latitude_band":"T","contour_class":"between","rise_from_previous_m":-135},{"name":"Pine Saddle","utm_zone":11,"latitude_band":"T","contour_class":"index","rise_from_previous_m":195}]}

## East / South hint

Station at 151 deg 12 min E, 33 deg 52 min S: zone (180+151)/6 = 55 so 56; band 33/8 = 4 so south letter 4 = H.
