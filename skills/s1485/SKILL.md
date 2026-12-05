---
name: s1485
description: Judge each requirement in a carrier's operating rules, qualification guidelines, or training/testing program against the cited regulation as compliant or non-compliant.
---

# Carrier Rules and Training Compliance Check (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"carrier": "<carrier name>", "document_type": "<operating_rules|qualification_guidelines|training_testing_program>", "regulation": "<regulation identifier>", "findings": [{"item_id": "<item id>", "status": "<compliant|non_compliant>"}]}

## Steps

1. Copy the carrier name exactly, with original capitalization and spelling.
2. Set document_type from the phrase naming the document. Operating rules -> operating_rules. Qualification guidelines -> qualification_guidelines. Training program or testing program -> training_testing_program.
3. Copy the regulation identifier exactly (for example `49 CFR 242.101`).
4. For EACH numbered requirement item in the input, in the order given, produce one findings entry.
5. Copy item_id exactly as written (for example `TT-01`). Do not renumber, skip, merge or reorder items.
6. Status rule: `compliant` ONLY when the carrier's practice fully meets the stated requirement. Status is `non_compliant` when the practice is missing, omits any part of the requirement, is discretionary where the requirement is mandatory, or contradicts it. Note: the everyday word "compliant" must not be applied to partial coverage; if any part is missing, it is `non_compliant`.
7. Do not include any key other than carrier, document_type, regulation, findings, item_id and status.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop an item because its wording is short or unusual.
- Do not mark an item compliant because the carrier mentions the topic; the practice must meet the requirement.
- Do not invent item ids. Copy them exactly.
- Do not output the status as yes/no; use compliant or non_compliant.

## Examples

### Example 1
Input:
Carrier: Harbor Supply Co. Regulation: 49 CFR 242.101. Document type: training and testing program.
Item TT-01 requires an annual written test on operating rules. Carrier practice: the annual written test on operating rules is administered each calendar year.
Item TT-02 requires refresher training after any rule violation. Carrier practice: refresher training is scheduled only at the supervisor's discretion.
Output:
{"carrier": "Harbor Supply Co", "document_type": "training_testing_program", "regulation": "49 CFR 242.101", "findings": [{"item_id": "TT-01", "status": "compliant"}, {"item_id": "TT-02", "status": "non_compliant"}]}

### Example 2
Input:
Carrier: Ridgeway Freight LLC. Regulation: 49 CFR 240.123. Document type: qualification guidelines.
Item QG-03 requires that engineers be re-qualified every 24 months. Carrier practice: re-qualification occurs every 24 months with documented records.
Item QG-07 requires that the carrier retain qualification records for 3 years. Carrier practice: records are retained for 2 years.
Item QG-09 requires a vision screening before initial qualification. Carrier practice: vision screening is required before initial qualification.
Output:
{"carrier": "Ridgeway Freight LLC", "document_type": "qualification_guidelines", "regulation": "49 CFR 240.123", "findings": [{"item_id": "QG-03", "status": "compliant"}, {"item_id": "QG-07", "status": "non_compliant"}, {"item_id": "QG-09", "status": "compliant"}]}
