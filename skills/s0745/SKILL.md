---
name: s0745
description: Read a design studio asset log and decide, for every image, photo or work-product file, its class and its archive action, then total the actions as JSON.
---

# Maintain the Design Archive (Project 90, <= 3B Tier)

You get an asset log: a studio name, a purge-before date, and one row per file.
Each row has: file name, checksum, last-modified date, project status, usage rights.
You answer with ONE JSON object. No markdown fences. No extra words.

## Output Format

{"studio": "<studio name>",
 "items": [
  {"file_name": "<name>", "asset_class": "<class>", "action": "<action>"}
 ],
 "archived_count": 0, "purged_count": 0, "duplicate_count": 0, "active_count": 0}

- "items" has exactly one entry per log row, in the SAME order as the log.
- Copy studio and file names character for character (keep capital letters, spaces, dots, extension).

## Steps

1. Copy the studio name exactly as in the log heading.
2. Read the purge-before date (YYYY-MM-DD).
3. Go through the rows from first to last. For each row do 3a, 3b, 3c.

3a. asset_class: look ONLY at the text after the LAST dot of the file name, ignore capitals.
- photo: jpg, jpeg, cr2, nef, raw, heic
- image: png, svg, gif, tif, tiff, eps, bmp
- work_product: ai, psd, indd, pdf, fig, sketch
- other: anything else, or no dot at all (txt, zip, docx ...)

3b. action: use the FIRST rule that matches. Stop at the first match.
1. remove_duplicate: this row's checksum is the same as the checksum of ANY EARLIER row (even if that earlier row was itself removed). The first row with a checksum is never a duplicate of itself.
2. keep_active: project status is active (also "in progress", "still open").
3. archive_restricted: usage rights are restricted (also "client-owned, no reuse", "license limited"). Restricted files are never purged.
4. purge: project status is cancelled (also "dropped", "killed") AND last-modified date is EARLIER than the purge-before date. Same date is NOT earlier, so it does not purge.
5. archive: everything else (for example delivered, or cancelled but modified on or after the purge-before date).

Status words: delivered = "delivered", "final approved", "closed out".
Rights words: cleared = "cleared", "licensed for reuse", "studio-owned".

Date compare: compare year first, then month, then day. 2021-12-31 is earlier than 2022-01-01.

4. Keep a running list of checksums seen so far while you go down the rows. Add each row's checksum to the list AFTER deciding that row.
5. Totals, counted from your items list:
- archived_count = rows with action archive PLUS rows with action archive_restricted
- purged_count = rows with action purge
- duplicate_count = rows with action remove_duplicate
- active_count = rows with action keep_active
6. The four totals together must equal the number of rows. Check this before answering.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not change capital letters in names: `Dock_Photo_07.JPG` stays `Dock_Photo_07.JPG`.
- Do not sort or skip rows. Same order as the log, every row.
- Do not use the file name to find duplicates. Only the checksum counts.
- A file with several dots such as `Logo.final.v2.png`: the class comes from `png`.
- A duplicate of an active file is still remove_duplicate (rule 1 comes first).
- Numbers in the totals are plain integers, not strings.
- Only these action words: remove_duplicate, keep_active, archive_restricted, purge, archive.

## Example 1

Input:
Studio archive log - Harbor Supply Co
Purge-before date: 2022-01-01
File | Checksum | Last modified | Project status | Usage rights
Spring_Flyer.AI | 9f2c41 | 2023-05-02 | delivered | cleared
Dock_Photo_07.JPG | 41be77 | 2020-11-19 | cancelled | cleared
Spring_Flyer_copy.ai | 9f2c41 | 2023-05-03 | delivered | cleared
Logo.final.v2.png | c07d19 | 2024-02-10 | in progress | client-owned, no reuse
Client_Mark.svg | d55a02 | 2021-03-08 | delivered | restricted

Reasoning:
- Spring_Flyer.AI: ai = work_product. First 9f2c41. Delivered, cleared, not cancelled -> archive.
- Dock_Photo_07.JPG: jpg = photo. New checksum. Cancelled and 2020-11-19 is before 2022-01-01 -> purge.
- Spring_Flyer_copy.ai: ai = work_product. 9f2c41 seen in row 1 -> remove_duplicate.
- Logo.final.v2.png: png = image. New checksum. In progress -> keep_active (rule 2 before rights).
- Client_Mark.svg: svg = image. New checksum. Not active. Restricted -> archive_restricted.
- Totals: archived 2 (archive + archive_restricted), purged 1, duplicates 1, active 1. 2+1+1+1 = 5 rows.

Output:
{"studio": "Harbor Supply Co", "items": [{"file_name": "Spring_Flyer.AI", "asset_class": "work_product", "action": "archive"}, {"file_name": "Dock_Photo_07.JPG", "asset_class": "photo", "action": "purge"}, {"file_name": "Spring_Flyer_copy.ai", "asset_class": "work_product", "action": "remove_duplicate"}, {"file_name": "Logo.final.v2.png", "asset_class": "image", "action": "keep_active"}, {"file_name": "Client_Mark.svg", "asset_class": "image", "action": "archive_restricted"}], "archived_count": 2, "purged_count": 1, "duplicate_count": 1, "active_count": 1}

## Example 2 (edge cases)

Input:
Lantern Row Studio asset register. Purge anything cancelled before 2023-06-30.
brochure_layout.INDD, sum 77ab10, edited 2022-09-14, status dropped, rights licensed for reuse
notes.txt, sum 0c11de, edited 2024-01-05, status closed out, rights cleared
Team Portrait 3.heic, sum e4e4e4, edited 2023-06-30, status cancelled, rights cleared

Reasoning:
- brochure_layout.INDD: indd = work_product. Cancelled, 2022-09-14 is before 2023-06-30 -> purge.
- notes.txt: txt = other. Delivered -> archive.
- Team Portrait 3.heic: heic = photo. Cancelled but date equals the cutoff, not earlier -> archive.
- Totals: archived 2, purged 1, duplicates 0, active 0.

Output:
{"studio": "Lantern Row Studio", "items": [{"file_name": "brochure_layout.INDD", "asset_class": "work_product", "action": "purge"}, {"file_name": "notes.txt", "asset_class": "other", "action": "archive"}, {"file_name": "Team Portrait 3.heic", "asset_class": "photo", "action": "archive"}], "archived_count": 2, "purged_count": 1, "duplicate_count": 0, "active_count": 0}
