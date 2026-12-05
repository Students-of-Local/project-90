---
name: s0599
description: Summarize the pertinent legal or insurance details, or sections of statutes and case law, from a reference-book excerpt into a structured ready-reference record.
---

# Legal and Insurance Detail Summary (Project 90, <= 3B Tier)

## Input

The input is a reference-book excerpt. It contains a source title with an edition year, followed by provisions: statute sections, case-law holdings, or insurance policy clauses. Each provision states a citation, a jurisdiction, an effective year, a penalty or limit in dollars, a notice period in days, and whether it applies.

## Output Format

Return one JSON object and nothing else. No markdown fences. No prose.

{"source": {"source_title": "...", "edition_year": 2019}, "summaries": [ {"citation": "...", "kind": "statute", "jurisdiction": "...", "effective_year": 2008, "penalty_amount": 25000, "notice_days": 30, "applies": "yes"} ]}

## Steps

1. Copy the source title exactly as printed, with its original capitalization.
2. Copy the edition year as an integer.
3. For each provision, in the order it appears, make one entry in `summaries`.
4. Copy `citation` and `jurisdiction` character for character, keeping the original capitalization.
5. Set `kind` to exactly one of `statute`, `case_law`, `policy_clause`. Use the cue words to decide.
6. Set `effective_year` to the four-digit year as an integer.
7. Set `penalty_amount` to the dollar figure as a number, removing every thousands separator. `233,000` becomes `233000`. Count the digit groups: each comma stands for three more digits.
8. Set `notice_days` to the day count as an integer.
9. Set `applies` to exactly `yes` or `no`. Use `no` when the provision is excluded or inapplicable. Use `yes` only when it covers or governs the stated matter.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not lowercase or retitle citations, jurisdictions or source titles.
- Do not drop a provision, reorder provisions, or merge two of them.
- Do not write a penalty with commas. Keep every digit.
- Do not write `applies` as true or false. Use the strings `yes` or `no`.

## Examples

### Example 1
Input:
Source: Harlow Code Annotated, 2019 edition.
Provision: Sec. 4.12 (statute), State of Varen, effective 2008. Penalty $25,000. Notice 30 days. This section governs the matter.
Output:
{"source": {"source_title": "Harlow Code Annotated", "edition_year": 2019}, "summaries": [{"citation": "Sec. 4.12", "kind": "statute", "jurisdiction": "State of Varen", "effective_year": 2008, "penalty_amount": 25000, "notice_days": 30, "applies": "yes"}]}

### Example 2
Input:
Source: Harlow Code Annotated, 2019 edition.
Provision: Dunmore v. Ostrava Mutual (case law), Province of Ketta, effective 2015. No penalty stated, so 0. Notice 14 days. The holding does not apply here.
Output:
{"source": {"source_title": "Harlow Code Annotated", "edition_year": 2019}, "summaries": [{"citation": "Dunmore v. Ostrava Mutual", "kind": "case_law", "jurisdiction": "Province of Ketta", "effective_year": 2015, "penalty_amount": 0, "notice_days": 14, "applies": "no"}]}
