---
name: s1211
description: Read a production order and list the type and size of each item scheduled for printing and mailing.
---

# Read Production Orders For Types And Sizes (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with key `items`, an array with one object per item in the order listed. Each object has `item_type` and `size`. No markdown fences, no extra prose.

## Steps

1. Find every line that schedules an item for printing and mailing.
2. For each such line, take the item type word (postcard, letter, flyer, catalog, envelope, booklet, label, brochure).
3. Copy the size exactly as written, keeping the original capitalization and spacing.
4. Keep the items in the order the order lists them.
5. Do not add items that are not scheduled.

## Traps (Do Not Do These)

- Do not change the size text (do not convert units or reformat numbers).
- Do not drop an item because its size looks unusual.
- Do not invent an item type that is not named in the order.

## Examples

### Example 1
Input:
Order 4471. Print and mail: Postcard, 6 x 9 in, 12000 pieces. Envelope, 9 x 12 in, 3000 pieces.
Output:
{"items": [{"item_type": "postcard", "size": "6 x 9 in"}, {"item_type": "envelope", "size": "9 x 12 in"}]}

### Example 2
Input:
For the Harbor Supply Co mailing, print Flyer, 8.5 x 11 in, and Brochure, 11 x 17 in folded.
Output:
{"items": [{"item_type": "flyer", "size": "8.5 x 11 in"}, {"item_type": "brochure", "size": "11 x 17 in folded"}]}
