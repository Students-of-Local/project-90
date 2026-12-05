---
name: s0854-mri-order-review
description: Review each physician order on an MRI worklist and confirm or hold the prescribed exam, as a JSON worksheet.
---

# MRI Order Review (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences, no other text.
One object per order, in the same order as the input. Skeleton:

{"orders":[
{"order_no":"ORD-48213","region":"lumbar_spine","contrast":"without","correct_code":"72148","code_written":"72148","laterality":"not_stated","signed":"yes","patient_match":"yes","implant":"none","egfr_check":"not_needed","decision":"confirm","reason":"none"}
]}

All values are lowercase words from the lists below, EXCEPT `order_no` and `code_written`:
copy those two character for character from the input (`ORD-48213`, `72148`).

## Steps (do every order, one at a time)

1. order_no: copy exactly as printed.
2. region (pick one): brain (brain, head) | cervical_spine (cervical, C-spine, neck) |
   lumbar_spine (lumbar, L-spine, low back) | shoulder | knee | abdomen (abdomen, abd).
3. contrast (pick one):
   - without = w/o contrast, without contrast, non-contrast
   - with = with contrast, w/ contrast, post-contrast only
   - with_and_without = BOTH words appear: with and without, w/ and w/o, pre and post contrast
4. correct_code: look up region + contrast in this table (NOT the code on the order):
   - brain: without 70551 | with 70552 | with_and_without 70553
   - cervical_spine: without 72141 | with 72142 | with_and_without 72156
   - lumbar_spine: without 72148 | with 72149 | with_and_without 72158
   - shoulder: without 73221 | with 73222 | with_and_without 73223
   - knee: without 73721 | with 73722 | with_and_without 73723
   - abdomen: without 74181 | with 74182 | with_and_without 74183
5. code_written: the 5-digit CPT code the ordering office wrote (digits only, drop "CPT").
6. laterality: left (left, Lt, L) | right (right, Rt, R) | bilateral (bilat) |
   not_stated (n/a, side not specified, nothing written).
7. signed: yes = e-signed / signed by a physician. no = unsigned / signature missing / pending
   signature. The word "unsigned" means no.
8. patient_match: yes = name and DOB match the schedule. no = DOB mismatch / name differs.
9. implant: none (no implants) | mr_conditional (MR conditional) | mr_unsafe (MR unsafe, not MR safe).
10. egfr_check:
    - contrast is without -> not_needed (ignore the eGFR number)
    - contrast is with or with_and_without: eGFR number BELOW 30 -> low;
      30 or higher -> ok (exactly 30 is ok)
11. reason: go down this list, STOP at the first line that is true:
    1. signed is no -> unsigned_order
    2. patient_match is no -> patient_mismatch
    3. code_written is different from correct_code -> code_mismatch
    4. region is shoulder or knee AND laterality is not_stated -> laterality_missing
    5. implant is mr_unsafe -> implant_unsafe
    6. egfr_check is low -> egfr_low
    7. none of the above -> none
12. decision: reason is none -> confirm. Any other reason -> hold.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not copy correct_code from the order. It comes only from the table in step 4.
- Only ONE reason per order: the first true line in step 11.
- not_stated side is fine for brain, spines and abdomen. It only matters for shoulder and knee.
- mr_conditional is NOT a problem. Only mr_unsafe holds the order.
- A without-contrast order is never held for eGFR, even if the eGFR is 12.
- Keep every order, even held ones, in input order. Do not skip or merge orders.
- Count digits: copy `72148` exactly, never 7214 or 721480.
- Layouts vary (table rows, one line per order, multi-line blocks, abbreviations). Read all
  lines of an order block before filling its fields.

## Example

Input:
```
Harbor Imaging Center - MRI worklist 10 Mar
#1 ORD-48213 | Ana Reyes | e-signed Dr. Lin | name and DOB match
   MRI lumbar spine w/o contrast (CPT 72148) | side n/a | no implants | eGFR 88
#2 ORD-48220 | Tom Baker | signature missing | name and DOB match
   MRI R knee w/ and w/o contrast (CPT 73722) | MR conditional implant | eGFR 70
#3 ORD-48231 | Mei Chen | signed by Dr. Okafor | name and DOB match
   MRI shoulder with contrast (CPT 73222) | side not specified | no implants | eGFR 75
#4 ORD-48244 | Luis Ortega | signed by Dr. Lin | name and DOB match
   MRI brain with contrast (CPT 70552) | side n/a | no implants | eGFR 24
```

Output:
{"orders":[
{"order_no":"ORD-48213","region":"lumbar_spine","contrast":"without","correct_code":"72148","code_written":"72148","laterality":"not_stated","signed":"yes","patient_match":"yes","implant":"none","egfr_check":"not_needed","decision":"confirm","reason":"none"},
{"order_no":"ORD-48220","region":"knee","contrast":"with_and_without","correct_code":"73723","code_written":"73722","laterality":"right","signed":"no","patient_match":"yes","implant":"mr_conditional","egfr_check":"ok","decision":"hold","reason":"unsigned_order"},
{"order_no":"ORD-48231","region":"shoulder","contrast":"with","correct_code":"73222","code_written":"73222","laterality":"not_stated","signed":"yes","patient_match":"yes","implant":"none","egfr_check":"ok","decision":"hold","reason":"laterality_missing"},
{"order_no":"ORD-48244","region":"brain","contrast":"with","correct_code":"70552","code_written":"70552","laterality":"not_stated","signed":"yes","patient_match":"yes","implant":"none","egfr_check":"low","decision":"hold","reason":"egfr_low"}
]}

Note for order #2: the code on the order (73722) is also wrong, but the order is unsigned,
and unsigned_order comes first in the list, so the reason is unsigned_order.
