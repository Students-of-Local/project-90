---
name: d1-batch-search-filter
description: Filter and route ONE realistic record against ONE search query for a batch pipeline, returning relevance, owner route, priority, follow-up, and record kind on <=3B local models.
---

# Batch Search and Filter Card

Read ONE search QUERY and ONE RECORD. Output ONE raw JSON object with 5 keys.

## Input shape

Line 1 is QUERY: followed by the search phrase in double quotes. The RECORD block has key lines such as kind, source, filename, subject, title, body, transcript, caption, description, and tags.

## Hard output rules

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER use markdown fences, backticks, or prose before or after the JSON.
- Use EXACTLY these 5 keys: relevant, route, priority, needs_followup, category.
- Booleans are true or false, never "yes", "no", or 1.
- Copy every enum value exactly as written, in lowercase with underscores.

## Rule 1: category

category: the record kind taken from the kind line first, then the source and filename lines.
category email: kind email, mail, or eml, or a message with a from and subject line.
category ticket: kind ticket, case, or jira, or a help desk record with a ticket id.
category call: kind call, voicemail, or audio, or a voice transcript line.
category image: kind image, photo, scan, or screenshot, or a caption line for a picture.
category file: kind file, txt, log, md, or csv, or a local note or log file name.
category doc: kind doc, document, pdf, or docx, or a contract, invoice, or statement file.

## Rule 2: relevant

relevant: true when the QUERY term, without its quotes, appears in the record text exactly as written, ignoring case, in the subject, title, body, transcript, caption, description, filename, or tags line.
- A query of two or more words must appear as that whole phrase in a row.
- A query word is still a match when it sits inside a longer word, such as invoice inside invoices.
- False when the query term is not in that record text.

## Rule 3: route

route: the team that owns the record, taken from the first cue family listed below that appears in the record text; when no family cue appears, use the final value, which is the no-owner case.
route support: bug, error, stack trace, crash, broken, defect, login, cannot log in, password reset, outage, timeout, slow, 500, access denied, not loading.
route billing: invoice, payment, refund, charge, charged, receipt, subscription, statement, balance, late fee, wire transfer, credit card.
route sales: quote, quotation, pricing, demo, free trial, proposal, order form, purchase order, bulk order, discount.
route legal: contract, agreement, nda, lease, compliance, subpoena, terms of service, trademark, addendum, data processing agreement.
route hr: candidate, resume, interview, hiring, headcount, onboarding, payroll, benefits, pto, time off, offer letter, performance review, new hire.
route general: no family cue appears, so the record is routine admin with no owning team.

## Rule 4: urgency

Decide how fast the item needs attention from the cues below:
- urgent: deadline today, due today, expires today, asap, immediately, final notice, overdue, past due, outage, production down, p1, escalate, or security breach.
- low: no action needed, no action required, for your records, informational only, notice only, newsletter, digest, fyi, unsubscribe, marketing, or promo.
- normal: a routine request, review, approval, or future-dated deadline with no same-day emergency, outage, or informational-only cue.

## Rule 5: needs_followup

needs_followup: true when the record asks a person to act, which means it asks for a reply, approval, signature, confirmation, assignment, or a scheduled call; false when the record only informs.
needs_followup true: please reply, reply by, please respond, respond by, let us know, let me know, please confirm, confirm by, please approve, approval needed, needs approval, please sign, signature required, sign and return, please send, send us, please schedule, schedule a call, book a time, call me back, please call, assign this, awaiting your reply.
needs_followup false: no action needed, no action required, for your records, informational only, notice only, automated notification, do not reply, unsubscribe, receipt, newsletter, digest.

## Worked example

Input QUERY: "wire transfer" with RECORD kind email, subject Approval needed for wire transfer 5521, body Please approve the wire transfer before 5pm today, this is urgent.

Output: relevant true, owner billing, urgency urgent, follow-up true, kind email.

## Resume

Re-read the QUERY line and the kind, source, filename, subject, title, body, transcript, caption, and tags lines. Recompute the 5 fields with Rules 1 to 5 in order, then check that the JSON has exactly those 5 keys and no other text.
