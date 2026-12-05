---
name: s0596
description: Process title search requests to determine title evidence required, extract property descriptions, and identify involved parties.
---

# Title Evidence & Property Search Request Intake (Project 90, <= 3B Tier)

Process title search requests to identify the required type of title evidence, legal property descriptions, and all involved parties.

## Output Format

Return ONLY a single valid JSON object. Do not wrap in markdown fences (no ```json). Do not add commentary.

```
{
  "request_id": "REQ-00000",
  "evidence_type": "full_abstract",
  "search_period_years": 40,
  "property": {
    "parcel_id": "PARCEL-000",
    "legal_description": "...",
    "county": "County Name",
    "state": "ST"
  },
  "parties": [
    {
      "party_name": "Exact Name",
      "role": "buyer"
    }
  ]
}
```

## Field Definitions & Rules

1. `request_id`: Copy the request / order identifier character for character from the input.
2. `evidence_type`: Determine based on the request type or required title evidence indicated:
   - `full_abstract`: Full title search, abstract of title, complete 40+ year history or standard commercial/residential purchase search.
   - `preliminary_title_report`: Preliminary report, title commitment, PR, or binder for underwriting title insurance.
   - `owners_policy`: Owner's policy search or commitment explicitly issuing title protection to an owner/purchaser.
   - `mortgagee_policy`: Loan policy, lender's policy, or mortgagee commitment specifically for a mortgage lender or refinance.
   - `limited_search_report`: Two-owner, one-owner, bring-down, update, or lien search (non-insured informational title report).
   - `foreclosure_guarantee`: Foreclosure title report, trustee sale guarantee, or judicial foreclosure search.
3. `search_period_years`: The lookback/statutory period in years as an integer (e.g. 40, 30, 60). If not specified, default to 40 for full searches, 10 for limited searches, or as stated.
4. `property`:
   - `parcel_id`: Exact tax parcel number / APN.
   - `legal_description`: Exact legal lot/block/subdivision or metes-and-bounds description from the request.
   - `county`: Name of the county exactly as stated.
   - `state`: Two-letter state abbreviation.
5. `parties`: List every involved party mentioned in the request in order:
   - `party_name`: Full legal name or entity name exactly as written.
   - `role`: One of `buyer`, `seller`, `borrower`, `lender`, `current_owner`, `trustee`, `investor`.

## Traps & Guardrails
- Copy names and parcel numbers exactly with their original spelling and punctuation.
- Keep parties in the order they appear in the request.
- Do not include markdown ticks (```).

## Example

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):

Input:
TITLE SEARCH REQUISITION
Order: REQ-8821
Coverage: Preliminary Title Report (PR)
Period: 30 Years
County/State: Deschutes County, OR
Parcel: APN-402-198-22
Legal: Lot 4, Block 2, Juniper Crest Addition
Parties:
- Harold Vance Finch (Current Owner)
- Cascade Lending Corp (Lender)

Output:
{
  "request_id": "REQ-8821",
  "evidence_type": "preliminary_title_report",
  "search_period_years": 30,
  "property": {
    "parcel_id": "APN-402-198-22",
    "legal_description": "Lot 4, Block 2, Juniper Crest Addition",
    "county": "Deschutes",
    "state": "OR"
  },
  "parties": [
    {
      "party_name": "Harold Vance Finch",
      "role": "current_owner"
    },
    {
      "party_name": "Cascade Lending Corp",
      "role": "lender"
    }
  ]
}
