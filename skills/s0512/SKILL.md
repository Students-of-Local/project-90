---
name: s0512
description: Given a geographic data need, name an existing geographic information database and how to obtain it.
---

# Locate and Obtain Existing Geographic Information Databases (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: need, database, coverage, access, resolution_m.
No markdown fences. No extra prose.

## Steps

1. Copy the stated need exactly into "need".
2. Name the existing database into "database" exactly as the input states it.
3. Set "coverage" to one of: national, regional, local, global.
4. Set "access" to one of: open, licensed, request.
5. Set "resolution_m" to the integer metres stated.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent databases not in the input.
- Do not use values outside the allowed enums.

## Examples

### Example 1
Input: need land cover for a river basin; database Regional Land Cover Archive; regional coverage; open access; 30 m.
Output:
{"need": "land cover for a river basin", "database": "Regional Land Cover Archive", "coverage": "regional", "access": "open", "resolution_m": 30}
