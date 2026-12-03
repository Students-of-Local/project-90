---
name: s0596
description: Extract required title evidence types, property description and party names from a title search request.
---

# Title Search Request Extraction (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys and nothing else:

{"evidence_types": [...], "property_description": "...", "parties": [{"name": "...", "role": "..."}]}

No markdown fences. No prose before or after.

## Steps

1. Find every evidence item the request asks for (abstract of title, title insurance commitment, chain of title, tax certificate, lien search, judgment search, survey, or other).
2. Copy the property description exactly as written. Keep the original capitalization.
3. List every party named. Copy each name exactly, including suffixes such as Inc or LLC.
4. Give each party a role: grantor, grantee, owner, lender, borrower, or other.
5. Check the JSON before answering.

## Traps (Do Not Do These)

- Do not change capitalization of names or the property description.
- Do not drop name suffixes.
- Do not invent evidence types not requested.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Please search Lot 14, Block 3, Mapleridge Addition, Cedar County. Grantor: Harbor Supply Co. Grantee: Dana Okafor. We need an abstract of title and a tax certificate.
Output:
{"evidence_types": ["abstract_of_title", "tax_certificate"], "property_description": "Lot 14, Block 3, Mapleridge Addition, Cedar County", "parties": [{"name": "Harbor Supply Co", "role": "grantor"}, {"name": "Dana Okafor", "role": "grantee"}]}
