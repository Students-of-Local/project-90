---
name: s0512
description: Select an existing geographic information database for a study from a provided catalogue artifact and report how to obtain it.
---

# Locate and Obtain Existing Geographic Information Databases (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"selected_database": "<name>", "access_method": "<direct_download|api_request|license_application|not_available>", "coverage_km2": <integer>, "resolution_m": <number>}

## Steps

1. Read the study area size and the candidate database list.
2. Choose the candidate whose coverage is at least the study area size.
3. Copy its name exactly as written.
4. Map its access status to one access_method value using these cues: download or direct -> direct_download; api or request -> api_request; license or application -> license_application; not available or unavailable -> not_available.
5. Copy coverage in km2 as an integer and resolution in metres as a number.
6. Output only the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not add keys that are not listed.
- Do not round or convert units.

## Examples

### Example 1
Input: Study area 4200 km2. Candidate: Riverbend Terrain Grid, coverage 5000 km2, resolution 30 m, access by direct download.
Output: {"selected_database": "Riverbend Terrain Grid", "access_method": "direct_download", "coverage_km2": 5000, "resolution_m": 30.0}
