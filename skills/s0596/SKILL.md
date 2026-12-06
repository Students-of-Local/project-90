---
name: s0596
description: Read title search requests to determine required title evidence types, property descriptions, and involved parties.
---

# Title Search Request Intake and Classification (<= 3B Tier)

Follow these literal ordered steps to parse a title search request order into a JSON object.

## Output Format
Return ONLY raw JSON with no markdown formatting or prose:
{
  "order_number": "...",
  "search_type_requested": "full_search" | "two_owner_search" | "current_owner_search" | "update_search",
  "evidence_types_required": ["..."],
  "property_description": {
    "parcel_id": "...",
    "street_address": "...",
    "legal_description": "..."
  },
  "parties": [
    {
      "name": "...",
      "role": "grantor" | "grantee" | "borrower" | "buyer" | "seller" | "lender"
    }
  ]
}

## Steps
1. Copy `order_number` exactly as given in the request.
2. Determine `search_type_requested` from the order details:
   - `full_search`: comprehensive 40-to-60 year historical chain of title.
   - `two_owner_search`: search tracing back through the last two out-of-family conveyances / warranty deeds.
   - `current_owner_search`: search limited to the current vested deed of record.
   - `update_search`: date-down or bring-down search from effective date of prior policy to present.
3. Determine `evidence_types_required` (array of strings, sorted in order of appearance in the criteria):
   Select all that apply from:
   - `"deed_records"`: always required for any search type.
   - `"open_mortgages_and_liens"`: required for full, two_owner, and current_owner searches, or when liens/encumbrances are explicitly requested.
   - `"property_tax_status"`: required when ad valorem, municipal, or county tax certificates/assessments are specified.
   - `"judgment_and_lien_docket"`: required when court judgments, federal/state tax liens, or civil docket searches are specified.
   - `"plat_and_easement_records"`: required when subdivision maps, covenants, restrictions, or utility easements are requested.
   - `"date_down_endorsement"`: required for update_search.
4. Extract `property_description`:
   - `parcel_id`: Assessor Parcel Number / Tax ID string character-for-character.
   - `street_address`: full street address including city, state, and zip.
   - `legal_description`: complete legal description text (e.g. Lot/Block/Subdivision or Metes & Bounds) as stated.
5. Extract `parties` list in the exact order listed in the order facts, mapping each entity's `name` and designated `role` (`grantor`, `grantee`, `borrower`, `buyer`, `seller`, `lender`).

## Traps
- Do not wrap the JSON output in backticks (```json or ```).
- Copy all names, parcel numbers, and property descriptions verbatim without omitting punctuation or abbreviations.

## Worked Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
Title Search Order #TO-9901
Search Type: Current Owner Search
Property Address: 742 Evergreen Terrace, Springfield, OR 97477
Tax Parcel: 012-345-678
Legal Description: Lot 4, Block B, West Woods Addition, County of Lane
Parties: Homer Simpson (buyer), Montgomery Burns (seller)
Evidence required: deed records, open mortgages, municipal property tax status.

Output:
{
  "order_number": "TO-9901",
  "search_type_requested": "current_owner_search",
  "evidence_types_required": ["deed_records", "open_mortgages_and_liens", "property_tax_status"],
  "property_description": {
    "parcel_id": "012-345-678",
    "street_address": "742 Evergreen Terrace, Springfield, OR 97477",
    "legal_description": "Lot 4, Block B, West Woods Addition, County of Lane"
  },
  "parties": [
    {"name": "Homer Simpson", "role": "buyer"},
    {"name": "Montgomery Burns", "role": "seller"}
  ]
}