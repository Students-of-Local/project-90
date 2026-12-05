---
name: s0745
description: Read a design studio's file inventory and decide, per file, archive / keep_active / delete_duplicate / remove_license_expired / review, with the archive folder and totals, as JSON.
---

# Maintain the Image / Photo / Work-Product Archive (Project 90, <= 3B Tier)

The input is a studio asset inventory (table, bullet list or notes). Each file line lists a name, a type, a project status, an age, a size, a license and whether it is a duplicate. You output ONE JSON object. No markdown fences, no extra words.

## Output Format

{"files":[{"name":"<file name>","decision":"<decision>","folder":"<folder>"}],"archive_count":<integer>,"archive_total_mb":<number>}

- `files` has ONE entry per file line, in the same order as the input.
- `name`: copy the file name character for character (keep capitals, spaces, extension). Do not copy the row number.
- `decision` is one of: archive, keep_active, delete_duplicate, remove_license_expired, review.
- `folder` is one of: photos, images, work_products, none.

## Steps

1. List every file line in input order. Skip titles, headers, totals and footnotes that are not a file.
2. For each file read 5 things:
   - type: Photo or photograph = photo. Image or illustration = image. Work product or past project file = work_product.
   - project status: Active project or in progress = active. Delivered or closed out = delivered. Cancelled or abandoned = abandoned (the project was cancelled).
   - age: the number of months (30 months old = 30). Use the number as written.
   - license: License expired or license lapsed = expired. Anything else (Owned, studio-owned, License active, licensed through) = not expired.
   - duplicate: the file whose note says `duplicate of ...` or `exact copy of ...` is a duplicate (yes). The original file it copies is NOT a duplicate. `unique` = not a duplicate.
3. Pick the decision with the FIRST rule that matches (go in this order, stop at the first match):
   1. license expired -> remove_license_expired
   2. duplicate -> delete_duplicate
   3. status active -> keep_active
   4. status delivered -> archive
   5. status abandoned and age is 12 months or more -> archive
   6. status abandoned and age is under 12 months -> review
   (Exactly 12 months counts as 12 or more, so archive.)
4. Pick the folder: only if decision is archive: photo -> photos, image -> images, work_product -> work_products. Every other decision -> none.
5. archive_count = number of files with decision archive (a whole number, 0 if none).
6. archive_total_mb = add up the sizes of ONLY the archive files. Sizes are in MB; drop the unit and remove thousands commas: 1,240.5 MB is 1240.5 (keep every digit). Write the sum with one decimal (0.0 if none).
7. Re-read: same number of entries as file lines, same order, names copied exactly, folder none unless archive.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Rule order matters: an expired license beats everything, even a delivered project. A duplicate on an active project is delete_duplicate, not keep_active.
- The word `delivered` means the project is finished; it is archived unless rule 1 or 2 applies first.
- Do not archive active projects. Do not delete the original of a duplicate.
- Do not add the sizes of files that are not archived.
- Do not drop, add, merge or reorder files. Do not change names (no trimming of extensions, no lowercase).
- Do not invent fields.

## Example

Input:
Northgate Design Studio - asset inventory, quarterly clean-up
1 | Harbor Supply Co logo v3.psd | Work product | Delivered | 30 months old | 48.2 MB | Owned | unique
2 | Dock sunrise 0412.jpg | Photo | Active project | 3 months old | 6.5 MB | License active | unique
3 | Dock sunrise 0412 copy.jpg | Photo | Active project | 3 months old | 6.5 MB | License active | duplicate of row 2
4 | Fern pattern.ai | Image | Cancelled | 8 months old | 12.0 MB | Owned | unique
5 | Menu board.png | Image | Cancelled | 20 months old | 1,240.5 MB | Owned | unique
6 | Cafe stock 88.jpg | Photo | Delivered | 40 months old | 9.1 MB | License expired | unique

Reasoning:
1 delivered, not expired, unique -> archive, work_products
2 active -> keep_active
3 duplicate -> delete_duplicate
4 abandoned, 8 < 12 -> review
5 abandoned, 20 >= 12 -> archive, images
6 license expired -> remove_license_expired
archive_count = 2; total = 48.2 + 1240.5 = 1288.7

Output:
{"files":[{"name":"Harbor Supply Co logo v3.psd","decision":"archive","folder":"work_products"},{"name":"Dock sunrise 0412.jpg","decision":"keep_active","folder":"none"},{"name":"Dock sunrise 0412 copy.jpg","decision":"delete_duplicate","folder":"none"},{"name":"Fern pattern.ai","decision":"review","folder":"none"},{"name":"Menu board.png","decision":"archive","folder":"images"},{"name":"Cafe stock 88.jpg","decision":"remove_license_expired","folder":"none"}],"archive_count":2,"archive_total_mb":1288.7}

## Other layouts you may see

- Bullet list: `- Fern pattern.ai (illustration, cancelled, last modified 8 months ago, 12.0 MB, owned, unique)`. Read the same 5 things.
- Labelled blocks: `File: ...  Type: ...  Status: ...  Age: 8 months  Size: 12.0 MB  Rights: ...`. Same rules.
- Notes such as `exact copy of Fern pattern.ai` mark the copy as a duplicate; the named original stays unique unless its own line says duplicate.
- Keep file names exactly, including spaces, underscores, dashes and extensions such as .psd .ai .indd .jpg .png .tif.
- If every file is skipped by rules, files has the entries anyway: still list each file line.
