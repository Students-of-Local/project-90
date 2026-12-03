---
name: s1212
description: Read a job order and report the type of work, the quantity to produce, and the materials needed.
---

# Read Job Order (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, and nothing else. No markdown fences, no prose.

{"order_number": "<string>", "work_type": "<one enum value>", "quantity": <integer>, "unit": "<string>", "materials": [{"name": "<string>", "amount": <integer>}]}

## Steps

1. Find the job order number. Copy it character for character, with original capitalization.
2. Decide work_type from the cues in the order. Use the first enum value whose cue appears:
   - printing: "print", "printing"
   - copying: "copy", "copies", "copying"
   - collating: "collate", "collating"
   - binding: "bind", "binding"
   - laminating: "laminate", "laminating"
   - mailing_prep: "mailing", "insert", "fold"
   - other: none of the above.
3. Find the quantity to produce. Remove thousands separators and keep every digit: `12,500` becomes `12500`. Each comma stands for three digits.
4. Copy the unit word exactly as printed (for example `sheets`).
5. List every material named in the order. For each, copy the name exactly and take its amount as an integer with separators removed.
6. Check: quantity and every amount are integers, no commas, and every name matches the order text.

## Traps (Do Not Do These)

- Do not drop digits when removing commas: `233,000` is `233000`.
- Do not change capitalization of names or the order number.
- Do not write the quantity as a string.
- Do not invent materials that the order does not name.

## Examples

### Example 1
Input:
Job Order JO-1032. Print 2,500 sheets for Harbor Supply Co. Materials: Bond paper 20lb x 2600, Toner cartridge x 2.
Output:
{"order_number": "JO-1032", "work_type": "printing", "quantity": 2500, "unit": "sheets", "materials": [{"name": "Bond paper 20lb", "amount": 2600}, {"name": "Toner cartridge", "amount": 2}]}
