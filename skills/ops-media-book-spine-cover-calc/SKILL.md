---
name: ops-media-book-spine-cover-calc
description: Route one JSON specification for ops-media-book-spine-cover-calc (9 tasks) into a two-key JSON envelope with input first and task_id second.
---

# Media Print, Timecode, Audio, Safezone & Maker Suite

Return one JSON object with exactly two keys, in this order:
1. `"input"`: the complete original JSON object copied verbatim, preserving all nested fields, strings, numbers, booleans, nulls, and array order.
2. `"task_id"`: the exact task ID from the routing table matching the single top-level key in the original JSON object, even when its value is `{}` or `null`.

- Output ONLY the JSON object. No markdown fences, no commentary.
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one task_id)

| top-level JSON key | task_id |
| --- | --- |
| "book_spine" | `ops-media-book-spine-cover-calc` |
| "cmyk_tac" | `ops-media-print-cmyk-ink-cover` |
| "smpte_tc" | `ops-media-dropframe-timecode-conv` |
| "bwf_sync" | `ops-media-audio-stems-sync-offset` |
| "vo_wpm" | `ops-media-voiceover-script-wpm` |
| "comic_bleed" | `ops-media-comic-page-bleed-check` |
| "thumb_safezone" | `ops-media-thumbnail-safezone-qa` |
| "heatset_boss" | `ops-maker-heatset-insert-boss` |
| "soap_lye" | `ops-maker-soap-lye-saponify` |

## Example 1

Input:
{"book_spine":{"trim_width_in":6,"trim_height_in":9,"page_count":240,"caliper_in":0.0045}}

Output:
{"input":{"book_spine":{"trim_width_in":6,"trim_height_in":9,"page_count":240,"caliper_in":0.0045}},"task_id":"ops-media-book-spine-cover-calc"}

## Example 2

Input:
{"heatset_boss":{"thread_size":"M3","hole_type":"tapered","insert_length_mm":5.7,"min_wall_mm":1.6}}

Output:
{"input":{"heatset_boss":{"thread_size":"M3","hole_type":"tapered","insert_length_mm":5.7,"min_wall_mm":1.6}},"task_id":"ops-maker-heatset-insert-boss"}
