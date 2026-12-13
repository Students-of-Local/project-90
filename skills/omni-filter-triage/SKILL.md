---
name: omni-filter-triage
description: Triage multimodal item records against a search query into one routing card with module, priority, action, OCR, PII, match, and literal match reason on <=3B local models.
---

# Omni Filter and Triage Card

Triage ONE item record against ONE search query. Output ONE raw JSON object.

## Input Shape

Line 1 is QUERY. The ITEM block has key lines such as id, type, from, tags, title, body, transcript, description, filename, source, and flags.

## Hard Output Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER use markdown fences, backticks, or prose before or after the JSON.
- Use these EXACT 7 keys: modality_route, priority, action, needs_ocr, contains_pii, matches_query, match_reason.
- Booleans are true or false, never "yes", "no", or 1.
- Copy every enum value exactly as written here, in lowercase with underscores.

## Rule 1: modality_route (read the type line)

- skip when type is spam, duplicate, telemetry, corrupt, malware, or system.
- audio when type is audio, mp3, wav, m4a, voicemail, call, podcast, or transcript.
- image when type is image, jpg, jpeg, png, heic, photo, scan, or screenshot.
- table when type is csv, xlsx, tsv, sheet, or spreadsheet.
- document for every other type (email, pdf, docx, txt, md, note, letter, invoice).

## Rule 2: matches_query

- A tag query looks like tag:invoice. It matches when the tags line contains that tag as one of its comma-separated tags.
- A phrase query is wrapped in double quotes, such as "wire transfer". It matches when that phrase appears, ignoring case, in the title, body, transcript, description, tags, or filename.
- A query with no quotes and no tag: prefix is treated as a phrase.
- Otherwise matches_query is false.

## Rule 3: match_reason

- Copy the term from the QUERY line. The QUERY line is the only source for this field.
- Tag query: write the text after tag: exactly as written, with the tag: part removed.
- Phrase query: write the text between the double quotes exactly as written: every word, same order, same lowercase letters, no added or removed words, and no re-capitalizing to match a title or body.
- Never take match_reason from the tags, title, body, transcript, description, or filename, and never swap in a shorter word from those lines.
- Write plain text only: no quote characters around it, no tag: prefix, and no markdown.
- When matches_query is false, write an empty string "".
- The term keeps the QUERY's spelling and case even when the record shows it differently, so copy it character for character, not from the record.

## Rule 4: priority

- urgent when the record text or flags contain urgent, asap, overdue, past due, final notice, p1, escalate, deadline today, or due today.
- low when modality_route is skip, or the record text or flags contain low priority, fyi, newsletter, digest, promo, marketing, or telemetry.
- normal otherwise.
- urgent wins over low when both appear.

## Rule 5: needs_ocr

- true when modality_route is image.
- true when the record text contains scanned, scan, handwritten, no text layer, image-only, photo of, or fax.
- false otherwise, including every skip record.

## Rule 6: contains_pii

- true when the record contains any of: an email address (name@domain.tld), a phone number (three digits, three digits, four digits with dashes or spaces, or a plus country code), an SSN, a passport number, a date of birth, a card ending number, or a street address (house number plus street name plus Street, Ave, Rd, Lane, Drive, Blvd, Court, or Way).
- false otherwise.

## Rule 7: action (apply in this order, first hit wins)

1. modality_route is skip, so archive.
2. matches_query is false, so archive.
3. priority is urgent, so escalate.
4. needs_ocr is true, or modality_route is audio or table, so extract.
5. Otherwise keep.

## Worked Example

Input QUERY: tag:invoice with ITEM type: email, tags: invoice, finance, title: March statement, body: Total due 412.88, flags: urgent.

Output: modality_route document, priority urgent, action escalate, needs_ocr false, contains_pii false, matches_query true, match_reason invoice.

## Resume

Re-read the QUERY line and the type, tags, title, body, transcript, description, and flags lines. Recompute each field with Rules 1 to 7 in order, copy match_reason character for character from the QUERY line, then re-check that the JSON has exactly 7 keys and no other text.
