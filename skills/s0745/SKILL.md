---
name: s0745
description: Turn an archive log of a graphic designer's images, photos, and work products into a structured archive-maintenance record with counts and total size.
---

# Maintain Design Archive (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"archive_name": "...", "review_date": "YYYY-MM-DD", "entries": [...], "filed_count": N, "renamed_count": N, "retired_count": N, "total_kb": N}

Each entry has: "file_name", "kind", "status", "size_kb".

No markdown fences. No prose. JSON only.

## Steps

1. Copy the archive name exactly, keeping its original capitalization (e.g. `Harbor Supply Co`). Do not drop the `Archive:` label's content.
2. Copy the review date exactly as YYYY-MM-DD.
3. For each work item, in the order listed, make one entry:
   - `file_name`: copy exactly, with extension, original case.
   - `kind`: one of `image`, `photo`, `work_product`.
   - `status`: one of `filed`, `renamed`, `retired`.
   - `size_kb`: integer. Remove thousands separators: `12,450 KB` becomes `12450`. Count the digit groups: each comma stands for three more digits.
4. Count entries by status: `filed_count`, `renamed_count`, `retired_count`.
5. `total_kb` is the sum of all `size_kb` values, as an integer.

## Kind and Status Rules (exact)

- `photo`: the item is described as a photo or photograph.
- `image`: an illustration or graphic, not a photograph.
- `work_product`: layouts, mockups, brochures, logo packages, other finished design work.
- `retired` means removed or withdrawn from the active archive, even though it stays in the log. This is not the everyday sense of "old".
- `renamed` is used only when the log says renamed or relabelled.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add entries for items not in the log.
- Do not reorder items.
- Do not write sizes with commas.
- Do not drop any digit when removing separators.

## Examples

### Example 1
Input:
Archive: Harbor Supply Co
Review date: 2026-03-14
- poster_spring_v2.psd, layout, filed, 12,450 KB
- rooftop_photo_04.jpg, photograph, renamed, 3,180 KB
- icon_set_old.ai, graphic, retired, 640 KB

Output:
{"archive_name": "Harbor Supply Co", "review_date": "2026-03-14", "entries": [{"file_name": "poster_spring_v2.psd", "kind": "work_product", "status": "filed", "size_kb": 12450}, {"file_name": "rooftop_photo_04.jpg", "kind": "photo", "status": "renamed", "size_kb": 3180}, {"file_name": "icon_set_old.ai", "kind": "image", "status": "retired", "size_kb": 640}], "filed_count": 1, "renamed_count": 1, "retired_count": 1, "total_kb": 16270}
