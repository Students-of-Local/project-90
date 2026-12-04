---
name: s0274
description: Prepare raw survey data (organize by group, flag bad records, adjust and weight values) from a codebook and a raw data file, and answer with one JSON object.
---

# Prepare Survey Data for Processing (Project 90, <= 3B Tier)

You get a codebook and a raw data file. You organize the rows, check them for
inaccuracies, adjust the values and weight them. Answer with ONE JSON object.

## Output Format

No markdown fences, no extra words. Exactly this shape:

{"records":[{"id":"...","group":"...","sort_rank":1,"status":"...","adjusted_value":0,"weighted_value":0}],"valid_count":0,"weighted_mean":0}

- `records` has ONE entry for EVERY raw row, in the SAME order as the file.
  Never drop, merge or reorder rows (duplicates and bad rows stay in).
- `id`: copy the id character for character (same capitals, hyphens, digits).
- `group` is one of: `Coastal`, `Inland`, `Highland`.
  Codes: CST = Coastal, INL = Inland, HLD = Highland.
- `status` is one of: `ok`, `duplicate`, `missing`, `out_of_range`.

## Steps

1. From the codebook read: the valid range (min and max), the missing code,
   the unit factor, and the weight of each group.
   Remove thousands separators: `1,250` becomes `1250` (keep every digit).
2. List the raw rows in file order. Each row has an id, a group code and a raw value.
3. Give each row a `status`. Test in THIS order, first match wins:
   a. `duplicate`: the same id already appeared in an EARLIER row.
      (The first row with that id is NOT a duplicate; only the later ones.)
   b. `missing`: the raw value equals the missing code (for example -99 or 999).
   c. `out_of_range`: raw value is smaller than the min or larger than the max.
      A value equal to min or max is fine (that is `ok`).
   d. otherwise `ok`.
   Note: `missing` here means the raw value equals the missing code, nothing else.
4. For `ok` rows only:
   `adjusted_value` = raw value x unit factor.
   `weighted_value` = adjusted_value x weight of the row's group.
   Round to 2 decimals if needed.
   For every row that is not `ok`, set both to 0.
5. `sort_rank`: put ALL rows in order Coastal first, then Inland, then Highland;
   inside one group keep file order. Rank 1, 2, 3, ... in that order.
   Every rank from 1 to the number of rows is used exactly once.
   (Rows stay in file order in the output; only the number changes.)
6. `valid_count` = number of rows with status `ok`.
7. `weighted_mean` = (sum of weighted_value of ok rows) divided by
   (sum of the group weights of those same ok rows). Round to 2 decimals.
   Use the weight once per ok row. If there are no ok rows, use 0.
8. Check: same number of records as raw rows; ranks are unique; non-ok rows are 0 and 0.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not delete duplicate or bad rows. Keep them with their status.
- Do not mark the FIRST occurrence of an id as duplicate.
- Do not apply the range to the adjusted value; the range is for the raw value.
- Do not weight non-ok rows or count them in the mean.
- Do not change an id (no lowercasing, no trimming of hyphens).
- Numbers are JSON numbers, not strings.

## Example

Input:
CODEBOOK Household Energy Survey
Valid range: 100 to 900. Missing code: -99. Unit factor: 0.5
Weights: CST 1.2, INL 0.8, HLD 1.5
RAW FILE (id, group, value)
HH-201,INL,400
HH-202,CST,-99
HH-203,HLD,520
HH-201,INL,410
HH-204,CST,1500
HH-205,CST,300

Work:
- row1 ok: 400 x 0.5 = 200.0; x 0.8 = 160.0
- row2 missing (-99)
- row3 ok: 520 x 0.5 = 260.0; x 1.5 = 390.0
- row4 duplicate (HH-201 seen in row 1)
- row5 out_of_range (1500 > 900)
- row6 ok: 300 x 0.5 = 150.0; x 1.2 = 180.0
- ranks: Coastal rows 2,5,6 get 1,2,3; Inland rows 1,4 get 4,5; Highland row 3 gets 6
- valid_count 3; weighted sum 730.0; weights 0.8+1.5+1.2 = 3.5; 730/3.5 = 208.57

Output:
{"records":[{"id":"HH-201","group":"Inland","sort_rank":4,"status":"ok","adjusted_value":200.0,"weighted_value":160.0},{"id":"HH-202","group":"Coastal","sort_rank":1,"status":"missing","adjusted_value":0,"weighted_value":0},{"id":"HH-203","group":"Highland","sort_rank":6,"status":"ok","adjusted_value":260.0,"weighted_value":390.0},{"id":"HH-201","group":"Inland","sort_rank":5,"status":"duplicate","adjusted_value":0,"weighted_value":0},{"id":"HH-204","group":"Coastal","sort_rank":2,"status":"out_of_range","adjusted_value":0,"weighted_value":0},{"id":"HH-205","group":"Coastal","sort_rank":3,"status":"ok","adjusted_value":150.0,"weighted_value":180.0}],"valid_count":3,"weighted_mean":208.57}

Ids may look like `Harbor-07a`: copy them exactly, capital letters and all.
If the checker prints FIX lines, correct exactly those items and answer again.
