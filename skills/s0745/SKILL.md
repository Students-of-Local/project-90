---
name: s0745
description: Read a design studio archive intake register and decide, file by file, what to archive, keep active, delete or hold for rights; output one JSON object.
---

# Maintain Design Archive (Project 90, <= 3B Tier)

Input: a register of design files (one row per file) plus a policy line with a cutoff date.
Output: ONE JSON object. No markdown fences, no extra words.

## Output Format

{"files":[{"file_name":"<name>","action":"<action>","folder":"<folder>"}],"archived_count":0,"deleted_count":0,"held_count":0,"kept_active_count":0}

- "files" has ONE entry for EVERY register row, in the same order as the input.
- action is one of: archive, keep_active, delete, hold_for_rights
- folder is one of: finals, photos, source_files, none

## Step 1: Read each row

For every row write down 5 things:
1. file_name: copy it character for character (capitals, spaces, extension). Example: `Harbor Supply Co Logo Final.ai`.
2. kind (map the wording):
   - final artwork = "final artwork" or "delivered final"
   - working draft = "working draft" or "WIP file"
   - photo = "photograph" or "photo shoot image"
   - duplicate copy = "duplicate copy" or "dupe"
3. last_modified: the date, YYYY-MM-DD.
4. approval:
   - signed off = "client signed off" or "sign-off received"
   - awaiting = "awaiting sign-off" or "sign-off pending"
5. license:
   - owned = "owned in-house" or "own work"
   - licensed = "stock license active" or "license current"
   - expired = "stock license expired" or "license lapsed"

Also read `stale_before`: the cutoff date in the policy line.

## Step 2: Decide the action. Use the FIRST rule that matches, top to bottom

| # | If the row is | action | folder |
|---|---|---|---|
| 1 | license is expired (ANY kind, even a duplicate) | hold_for_rights | none |
| 2 | kind is duplicate copy | delete | none |
| 3 | kind is working draft AND last_modified is EARLIER than stale_before | archive | source_files |
| 4 | kind is working draft (not earlier: same day or later) | keep_active | none |
| 5 | kind is final artwork AND approval is signed off | archive | finals |
| 6 | kind is final artwork AND approval is awaiting | keep_active | none |
| 7 | kind is photo (owned or licensed) | archive | photos |

Notes:
- "hold_for_rights" only means the license is expired. It does not mean "on hold" for any other reason.
- Approval only matters for final artwork (rules 5 and 6). Ignore it for other kinds.
- Date compare: compare year first, then month, then day. 2024-01-20 is earlier than 2024-03-01. A date EQUAL to stale_before is NOT earlier.

## Step 3: Count

Count over all entries:
- archived_count = number of "archive"
- deleted_count = number of "delete"
- held_count = number of "hold_for_rights"
- kept_active_count = number of "keep_active"
The four counts add up to the number of rows.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not skip, merge or reorder rows. Do not drop duplicates from the list: they appear with action delete.
- Do not change a file name (no lowercase, no underscores added, no dropped extension).
- Check license expired FIRST, before kind.
- Do not add other keys.

## Example

Input:
Design Studio Archive Intake, Q2 2024
Policy: working drafts last modified before 2024-03-01 are stale.
| File | Type | Last modified | Client status | Image rights |
| Harbor Supply Co Logo Final.ai | delivered final | 2024-02-11 | client signed off | owned in-house |
| Harbor Supply Co Banner v2.psd | WIP file | 2024-01-20 | sign-off pending | owned in-house |
| Harbor Supply Co Banner v2 copy.psd | dupe | 2024-04-02 | sign-off pending | owned in-house |
| Dock Photo 0412.jpg | photograph | 2024-04-12 | sign-off pending | stock license expired |
| Brochure Cover Final.pdf | delivered final | 2024-05-01 | awaiting sign-off | license current |

Reasoning: row 1 final + signed off -> archive finals. Row 2 draft, 2024-01-20 is before 2024-03-01 -> archive source_files. Row 3 dupe -> delete. Row 4 license expired -> hold_for_rights. Row 5 final awaiting -> keep_active.

Output:
{"files":[{"file_name":"Harbor Supply Co Logo Final.ai","action":"archive","folder":"finals"},{"file_name":"Harbor Supply Co Banner v2.psd","action":"archive","folder":"source_files"},{"file_name":"Harbor Supply Co Banner v2 copy.psd","action":"delete","folder":"none"},{"file_name":"Dock Photo 0412.jpg","action":"hold_for_rights","folder":"none"},{"file_name":"Brochure Cover Final.pdf","action":"keep_active","folder":"none"}],"archived_count":2,"deleted_count":1,"held_count":1,"kept_active_count":1}

## Last check before answering

- Same number of entries as rows, same order?
- Every file_name copied exactly?
- Counts match the actions?
- If a FIX: line is shown, change only what it says.
