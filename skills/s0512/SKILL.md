---
name: s0512
description: State the existing geographic information database to locate and obtain, its data type, source type and access method.
---

# Locate and Obtain Existing Geographic Information Databases (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these four keys and no other text:

{"dataset": "<need, copied exactly>", "data_type": "<vector|raster|tabular>", "source_type": "<government|academic|commercial>", "access_method": "<download|web_service|request>"}

No markdown fences. No extra keys.

## Steps

1. Copy the geographic need phrase exactly into dataset.
2. Pick data_type from the cues: polygon, point data, boundaries, vector -> vector; raster, elevation grid, imagery, pixel -> raster; table, csv, attribute table, tabular -> tabular.
3. Pick source_type from the publisher: government, agency, public survey -> government; university, academic, research group -> academic; commercial, vendor, paid provider -> commercial.
4. Pick access_method: download, bulk file, direct file -> download; web service, api, wms, wfs -> web_service; request, on application, by request -> request.
5. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the wording of dataset.
- Do not invent values outside the enums.
- Do not add keys.

## Examples

### Example 1
Input: We need county boundary polygons for Harlow County. The agency publishes a bulk file download.
Output: {"dataset": "county boundary polygons", "data_type": "vector", "source_type": "government", "access_method": "download"}

### Example 2
Input: The university research group will send a regional elevation grid on request for the Northvale basin.
Output: {"dataset": "regional elevation grid", "data_type": "raster", "source_type": "academic", "access_method": "request"}
