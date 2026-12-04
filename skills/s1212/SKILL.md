---
name: s1212
description: Read a job order and report work type, quantity to produce, and materials needed.
---

# Job Order Reading (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, and nothing else. No markdown fences, no prose.

{"job_id": "...", "work_type": "...", "quantity": 0, "unit": "...", "materials": [{"name": "...", "quantity": 0}]}

## Steps

1. Find the job order number. Copy it exactly, with original capitalization and punctuation.
2. Find the work type. Use the first matching cue in this order:
   - printing: "print run", "printing", "printed"
   - copying: "copy run", "copying", "copies of"
   - collating: "collate", "collating"
   - binding: "bind", "binding", "bound"
   - laminating: "laminate", "laminating"
   - cutting: "cut to", "cutting", "trim"
   - folding: "fold", "folding"
   - other: any other operation
3. Find the quantity to be produced and the unit it is counted in (copies, pages, sheets, sets, or units). Remove thousands separators: `233,000` becomes `233000`. Keep every digit; each comma stands for three more digits.
4. List every material line in input order. Copy each material name exactly, with original capitalization. Remove thousands separators from each material quantity.
5. Check every field against the input before you answer.

## Traps (Do Not Do These)

- Do not change the capitalization of any name. `Harbor Bond Paper` stays `Harbor Bond Paper`.
- Do not drop a digit when removing commas. `233,000` is `233000`, not `23300`.
- Do not report the quantity as a string. `4500`, not `"4500"`.
- Do not merge or skip material lines. Output one entry per material line.
- Do not invent a unit. Use only the unit word the input gives for the quantity.
- Do not wrap output in fences.

## Examples

### Example 1
Input: Job order JO-1032. Print run of 4,500 copies. Materials: Harbor Bond Paper 2,250 sheets; Matte Ink Cartridge 3 units.
Output:
{"job_id": "JO-1032", "work_type": "printing", "quantity": 4500, "unit": "copies", "materials": [{"name": "Harbor Bond Paper", "quantity": 2250}, {"name": "Matte Ink Cartridge", "quantity": 3}]}

### Example 2
Input: Order JO-2210 calls for binding of 233,000 pages. Materials: Quillon Cover Board 12,000 sheets.
Output:
{"job_id": "JO-2210", "work_type": "binding", "quantity": 233000, "unit": "pages", "materials": [{"name": "Quillon Cover Board", "quantity": 12000}]}
