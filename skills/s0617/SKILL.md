---
name: s0617
description: Compile and maintain library circulation, materials, and equipment records as a JSON summary.
---

# Library Records Compilation (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"library_name": "...", "net_circulation": 0, "materials_off_shelf": 0, "equipment_out_of_service": 0, "equipment_status": "..."}

No markdown fences. No prose.

## Steps

1. Read the log excerpt. Copy the library branch name character for character with its original capitalization, for example `Harbor Street Branch`.
2. Find circulation checkouts and returns. net_circulation = checkouts minus returns.
3. Find total materials and materials on shelf. materials_off_shelf = total minus on shelf.
4. Find total equipment and equipment in service. equipment_out_of_service = total minus in service.
5. Set equipment_status: use `all_in_service` when the log says all in service; `some_out_of_service` when some items are out of service or under repair; `none_in_service` when none are in service.
6. When a number has thousands separators, drop the commas and keep every digit (`2,750` becomes `2750`).

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not lowercase or alter the library name.
- Do not add keys that are not in the schema.
- Do not output net_circulation as a string.

## Examples

### Example 1
Input:
Library: Harbor Street Branch. Circulation: 412 checkouts, 388 returns. Materials: 2,750 catalogued, 2,611 on shelf. Equipment: 18 items, 15 in service, some out of service.
Output:
{"library_name": "Harbor Street Branch", "net_circulation": 24, "materials_off_shelf": 139, "equipment_out_of_service": 3, "equipment_status": "some_out_of_service"}
