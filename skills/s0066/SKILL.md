---
name: s0066
description: Review one fund offering document or marketing piece, item by item, for regulatory compliance and output a JSON review with decisions and a release verdict.
---

# Compliance Review of Offering Documents and Marketing Materials (Project 90, <= 3B Tier)

You get the text of one document split into labeled items (slides, sections, paragraphs, checklist rows).
You reply with ONE JSON object. No ``` fences, no extra words.

## Output Format

{"document_title": "...", "document_type": "...", "audience": "...",
 "findings": [{"ref": "...", "rule_area": "...", "decision": "..."}],
 "issue_count": 0, "removal_count": 0, "overall": "..."}

## Steps

1. document_title: copy the title line of the document character for character (keep capitals). Leave out words like draft or for review.
2. document_type:
   - offering_document = private placement memorandum, offering memorandum, prospectus, term sheet, subscription document.
   - marketing_material = fact sheet, pitch deck, brochure, advertisement, web page, social post, investor email.
3. audience:
   - retail = general public, retail investors, individual investors.
   - qualified_investors = accredited investors, qualified purchasers, institutions.
4. Make one finding for EVERY labeled item, in the order they appear. Never skip, add or reorder.
   ref = the item label copied exactly (`Slide 3`, `Section 5.1 Fees`), no colon.
5. For each item pick its feature from the list below. Then use the table to get rule_area and decision. Do not write the feature itself.
6. issue_count = number of findings whose decision is NOT approve.
   removal_count = number of findings whose decision is remove.
7. overall: if removal_count is more than 0 -> do_not_release. Else if issue_count is more than 0 -> release_after_changes. Else -> approve_for_release.

## Feature -> rule_area and decision

Pick the feature by the words in the item. If an item has a guarantee word, use guarantee_language.

| words in the item (feature) | rule_area | decision |
|---|---|---|
| net of fees, after fees and expenses, 1-, 5- and 10-year returns (net_performance_with_periods) | performance_presentation | approve |
| gross of fees, before fees and expenses, gross returns only | performance_presentation | revise |
| best year only, one-year return only, single quarter shown | performance_presentation | revise |
| hypothetical, projected return, back-tested | performance_presentation | remove if audience is retail; revise if audience is qualified_investors |
| guaranteed, risk-free, cannot lose | prohibited_claims | remove |
| Source: or source and date cited | substantiation | approve |
| #1, top-ranked, best-performing, no source cited | substantiation | revise |
| testimonial with disclosure, compensation and client status disclosed | testimonials | approve |
| testimonial with no disclosure, compensation not disclosed | testimonials | revise |
| may lose money, loss of principal, risks include | risk_disclosure | approve |
| low risk, safe, no downside | risk_disclosure | remove if document_type is offering_document; revise if marketing_material |
| all fees listed, management fee + performance fee + expenses | fees_disclosure | approve |
| management fee only, performance fee not mentioned, expenses omitted | fees_disclosure | revise |
| accredited investors only, not registered under the Securities Act, eligibility legend shown | investor_eligibility | approve |
| no eligibility legend, legend omitted, no accredited investor legend | investor_eligibility | revise |
| required section checklist row: included, present in document | required_sections | approve |
| required section checklist row: not included, missing, not in document | required_sections | add_section |

Note: "not included" means absent. Check for "not" or "missing" before you read "included".
Note: the word remove only applies where the table says remove. A hypothetical projection to qualified_investors is revise.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not change capitals or spelling in document_title or ref.
- Do not drop an item because it looks fine. Fine items get approve.
- Do not use any rule_area or decision words other than the ones in the table.
- issue_count and removal_count are numbers, not text.

## Example 1 (marketing_material, retail)

Input:
Harbor Growth Fund Q3 Fact Sheet (draft for compliance review)
Distribution: general public
Slide 1: Fund returned 14.2% over the last year, net of fees and expenses; 1-, 5- and 10-year returns in the table.
Slide 2: Guaranteed to protect your principal.
Slide 3: A low risk strategy that keeps your money safe.
Slide 4: Ranked #1 by our own research. No source cited.

Output:
{"document_title": "Harbor Growth Fund Q3 Fact Sheet", "document_type": "marketing_material", "audience": "retail", "findings": [{"ref": "Slide 1", "rule_area": "performance_presentation", "decision": "approve"}, {"ref": "Slide 2", "rule_area": "prohibited_claims", "decision": "remove"}, {"ref": "Slide 3", "rule_area": "risk_disclosure", "decision": "revise"}, {"ref": "Slide 4", "rule_area": "substantiation", "decision": "revise"}], "issue_count": 3, "removal_count": 1, "overall": "do_not_release"}

## Example 2 (offering_document, qualified_investors)

Input:
Evergreen Credit Partners LP Confidential Private Placement Memorandum
Offered to accredited investors only.
Section 2 Fees: Management fee, performance fee and expenses are all fees listed in Table 2.
Section 5 Risk Factors: The partnership is safe, with stable returns and no downside.
Section 6 Target Returns: Hypothetical 12% projected return from our model.
Section 9 Legends: Interests are not registered under the Securities Act; accredited investors only.
Checklist: Conflicts of Interest - section not included.

Output:
{"document_title": "Evergreen Credit Partners LP Confidential Private Placement Memorandum", "document_type": "offering_document", "audience": "qualified_investors", "findings": [{"ref": "Section 2 Fees", "rule_area": "fees_disclosure", "decision": "approve"}, {"ref": "Section 5 Risk Factors", "rule_area": "risk_disclosure", "decision": "remove"}, {"ref": "Section 6 Target Returns", "rule_area": "performance_presentation", "decision": "revise"}, {"ref": "Section 9 Legends", "rule_area": "investor_eligibility", "decision": "approve"}, {"ref": "Checklist: Conflicts of Interest", "rule_area": "required_sections", "decision": "add_section"}], "issue_count": 3, "removal_count": 1, "overall": "do_not_release"}
