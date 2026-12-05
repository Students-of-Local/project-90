---
name: s0596
description: Read a title search request and output required title evidence types, property descriptions, and involved party names as JSON.
---

# Title Search Request Extraction (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly three keys, in this order: `evidence_types`, `properties`, `parties`. No markdown fences, no prose.

```
{"evidence_types": [...], "properties": [{"description": "..."}], "parties": [{"name": "..."}]}
```

## Steps

1. Read the whole request. Ignore boilerplate headers and footers.
2. Find every explicit order for title evidence. For each order, pick the enum value whose cue phrase appears. Keep request order. If the request says no evidence is required, output `["none_required"]`.
3. Find every property description (legal description, lot/block, or street address). Copy it exactly, dropping the label such as "Property:".
4. Find every involved party name. Copy each name exactly, with its original capitalization, including entity suffixes (LLC, Inc, Co).
5. Check: each enum value is from the allowed list; no duplicates; keys are exactly the three listed.

## Rules For Each Field

- Copy names and descriptions character for character. Keep capital letters, even when the name starts the line.
- `evidence_types` uses only the enum values listed in the schema. "Abstract" alone counts as `abstract_of_title`.
- Do not invent parties or properties that are not in the request.
- A bankruptcy cue is required for `bankruptcy_search`; a general "judgment" cue alone means `judgment_lien_search`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add a key not in the schema.
- Do not shorten a party name by dropping its suffix.
- Do not output evidence types that the request only mentions as background.

## Examples

### Example 1
Input: Order an abstract of title and a tax search for Lot 14, Block 3, Alder Ridge Subdivision. Parties: Harbor Supply Co and Marisol Ved.
Output: {"evidence_types": ["abstract_of_title", "tax_search"], "properties": [{"description": "Lot 14, Block 3, Alder Ridge Subdivision"}], "parties": [{"name": "Harbor Supply Co"}, {"name": "Marisol Ved"}]}

### Example 2
Input: Property: 88 Cinder Row. No evidence required beyond the existing file. Parties: Delmar Trust.
Output: {"evidence_types": ["none_required"], "properties": [{"description": "88 Cinder Row"}], "parties": [{"name": "Delmar Trust"}]}
