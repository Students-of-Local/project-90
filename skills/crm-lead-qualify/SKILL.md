---
name: crm-lead-qualify
description: Extract normalized contact info, headcount text, and intent category from an inbound lead form as flat JSON for deterministic CRM routing.
---

# CRM Lead Qualification (Project 90, <= 3B Tier)

Extract the active lead's final details from one form or message into ONE raw JSON object with these EXACT 6 keys:
contact_name, email, phone, company, employee_count_text, intent_category

Output ONLY one raw JSON object starting with { and ending with }.
A deterministic script handles formatting, honorific/suffix removal, E.164 phone parsing, size tiers, and routing owner assignment from your JSON.

## Extraction Rules

1. Resolve overrides first: when a later Update, Correction, Edit, Revised, or Actually line changes a field (name, email, phone, company, or headcount), extract the final updated value rather than the earlier value.
2. Focus on the active lead: when a log includes prior closed notes, internal reps, or a competitor being replaced, extract only the current submitter, their company, and their company's own headcount.
3. contact_name: copy the lead submitter's full name verbatim with exact original spelling, mixed case, and all accents/diacritics preserved.
4. email: copy only the lead's final email address (bare address only).
5. phone: copy the lead's final phone string verbatim (including country code or extension if present), or "" when missing, N/A, or none.
6. company: copy the lead's final organization name verbatim with exact original spelling and mixed case preserved.
7. employee_count_text: copy the lead company's numeric headcount or range as written (for example "45", "1.4k", "50-200", "0", or "solo"), or "" when N/A or unspecified. Keep company headcount separate from requested license seat counts or competitor sizes.
8. intent_category: classify the lead's current request using this strict priority order (1 through 5):
   1) "support_existing": existing customer needing technical help, bug fix, outage, login/SSO issue, error code, or billing/invoice help.
   2) "partnership": agency, reseller, channel, integration, affiliate, or co-marketing alliance inquiry.
   3) "pricing_quote": asking for pricing, quote, cost estimate, proposal, volume discount, or RFP rates.
   4) "demo_request": asking for a product demo, live walkthrough, pilot, sandbox, or trial evaluation.
   5) "general_inquiry": any other general question, security overview, press, analyst, or career inquiry.

## Downstream Normalization and Routing Spec (Applied by Renderer)

- Contact normalization: strip honorifics/suffixes, flip "Last, First", title-case all-caps/lowercase names, lowercase email, normalize phone to E.164 or null.
- company_size_tier from headcount (ranges use upper bound): 0-49 -> startup, 50-249 -> smb, 250-999 -> mid_market, 1000+ -> enterprise, unspecified -> unknown.
- routing_owner: support_existing -> support-team; partnership -> partner-team; general_inquiry -> inbound-sdr; demo_request or pricing_quote -> enterprise-ae (enterprise), mid-market-ae (mid_market), smb-ae (smb), inbound-sdr (startup or unknown).

## Examples

Example 1 Input:
Web Lead Form
Name: Dr. Priya Nair, MBA
Work Email: P.Nair@KestrelOps.example
Phone: (415) 555-0101
Company: Kestrel Ops Inc.
Company Size: 320 employees
Message: Could we book a live product walkthrough for our operations group?

Example 1 Output:
{"contact_name": "Dr. Priya Nair, MBA", "email": "P.Nair@KestrelOps.example", "phone": "(415) 555-0101", "company": "Kestrel Ops Inc.", "employee_count_text": "320", "intent_category": "demo_request"}

Example 2 Input:
From: TOMASZ KOWALSKI <tomasz@oldmill.example>
Company: Old Mill Works | Team: 18 staff
Phone: N/A
Inquiry: Please send pricing tiers and an annual quote for 25 user seats.
Update: actually change my email to tomasz@nordicmill.example and company to NORDIC MILLWORK.

Example 2 Output:
{"contact_name": "TOMASZ KOWALSKI", "email": "tomasz@nordicmill.example", "phone": "", "company": "NORDIC MILLWORK", "employee_count_text": "18", "intent_category": "pricing_quote"}

Example 3 Input:
Prior Closed Note: Alex Finch (a.finch@internal.example) called Rival Depot (4,500 employees).
Inbound Widget | Bayside Grid Corp. | 1.4k employees
Contact: Morales, Elena, Ph.D. | emorales@baysidegrid.example | 617-555-0109
Message: Originally asked about a partnership, but right now we are an existing customer and our SSO login broke after today's update.

Example 3 Output:
{"contact_name": "Morales, Elena, Ph.D.", "email": "emorales@baysidegrid.example", "phone": "617-555-0109", "company": "Bayside Grid Corp.", "employee_count_text": "1.4k", "intent_category": "support_existing"}
