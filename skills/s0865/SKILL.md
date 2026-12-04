---
name: s0865
description: Write a clerical report from laboratory animal care records and reconcile supply inventory counts.
---

# Laboratory Animal Clerical Report (Project 90, <= 3B Tier)

## Output Format

Reply with one JSON object and nothing else. No markdown fences, no prose.

{"facility": "<facility>", "report_date": "<YYYY-MM-DD>", "animals_recorded": <int>, "animals_fed": <int>, "supply_item": "<item>", "units_on_hand": <int>, "units_reordered": <int>, "reconciled": "<matches|short|over>"}

## Steps

1. Copy `facility` exactly as written in the record header, with original capitalization.
2. Copy `report_date` exactly as written, in YYYY-MM-DD form.
3. `animals_recorded` is the number of animal rows in the daily care log.
4. `animals_fed` is the number of animal rows whose feeding column reads yes.
5. Copy `supply_item` exactly as written in the inventory register, original capitalization.
6. `units_on_hand` is the physically counted units.
7. `units_reordered` is the logged units minus the counted units, if counted is less than logged; otherwise 0.
8. `reconciled` is `matches` when counted equals logged, `short` when counted is less than logged, `over` when counted is greater than logged.
9. When removing thousands separators, keep every digit: `233,000` becomes `233000`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names. `Harbor Lab Annex` stays `Harbor Lab Annex`.
- `short` means counted is strictly less than logged. Equal counts are `matches`, not `short`.
- Do not add fields that are not in the output format.

## Examples

### Example 1
Input facts: facility Harbor Lab Annex, date 2026-03-14, recorded 12, fed 11, item Bedding Chips, counted 9, logged 14.
Output:
{"facility": "Harbor Lab Annex", "report_date": "2026-03-14", "animals_recorded": 12, "animals_fed": 11, "supply_item": "Bedding Chips", "units_on_hand": 9, "units_reordered": 5, "reconciled": "short"}

### Example 2
Input facts: facility Quill Vivarium, date 2026-04-02, recorded 8, fed 8, item Feed Pellets, counted 30, logged 30.
Output:
{"facility": "Quill Vivarium", "report_date": "2026-04-02", "animals_recorded": 8, "animals_fed": 8, "supply_item": "Feed Pellets", "units_on_hand": 30, "units_reordered": 0, "reconciled": "matches"}
