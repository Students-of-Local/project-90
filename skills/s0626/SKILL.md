---
name: s0626
description: Compile bibliographies of specialized materials for architecture outside reading assignments.
---

# Compile Specialized Reading Assignment Bibliography

Compile outside reading bibliographies for architecture courses by evaluating specialized materials, eligibility for outside reading assignments, and required reading time.

## Output Format

Emit a single JSON object. No markdown fences, no explanatory text.

```
{
  "course_code": "<from input>",
  "assignment_title": "<from input>",
  "total_items": <integer count of all items>,
  "assigned_items_count": <integer count of included items>,
  "total_assigned_pages": <integer sum of pages for included items>,
  "estimated_reading_minutes": <integer: total_assigned_pages * 4>,
  "items": [
    {
      "item_id": "<from input>",
      "title": "<from input>",
      "material_type": "<monograph|journal_article|archival_spec|field_report>",
      "page_count": <integer>,
      "relevance_status": "<core_required|supplementary|excluded>",
      "assignment_decision": "<include|omit>"
    }
  ]
}
```

## Rules

1. Copy `course_code` and `assignment_title` exactly from the course assignment header.
2. Keep `items` in the exact original order of the candidate list.
3. For each item:
   - Copy `item_id`, `title`, and `material_type` exactly from the input.
   - Copy `page_count` as an integer.
   - Determine `relevance_status`:
     - If `specialized_topic_match` is `"yes"` and `availability` is `"library_reserve"` or `"digital_open"` -> `"core_required"`.
     - If `specialized_topic_match` is `"yes"` and `availability` is `"interlibrary_loan"` -> `"supplementary"`.
     - If `specialized_topic_match` is `"no"` or `availability` is `"restricted_archive"` -> `"excluded"`.
   - Determine `assignment_decision`:
     - If `relevance_status` is `"core_required"` or `"supplementary"` -> `"include"`.
     - If `relevance_status` is `"excluded"` -> `"omit"`.
4. Totals:
   - `total_items`: total number of items in `items`.
   - `assigned_items_count`: count of items with `assignment_decision` == `"include"`.
   - `total_assigned_pages`: sum of `page_count` for items with `assignment_decision` == `"include"`.
   - `estimated_reading_minutes`: `total_assigned_pages * 4` (assumes 4 minutes per specialized page).

## Example (EXAMPLE ONLY - do not copy names, IDs, or numbers into your answer)

Input:
Course Assignment Sheet
Course: ARCH-7201 Advanced Timber Typologies
Assignment: Reading Assignment 3: Heavy Timber Joinery & Moisture Movement

Candidate Materials:
- ID: MAT-01
  Title: Glulam Splice Dynamics Under Cyclic Loading
  Type: journal_article
  Pages: 18
  Topic Match: yes
  Availability: library_reserve

- ID: MAT-02
  Title: Medieval French Roof Framing Treatises
  Type: monograph
  Pages: 45
  Topic Match: yes
  Availability: interlibrary_loan

- ID: MAT-03
  Title: General Survey of Modern Concrete Forms
  Type: monograph
  Pages: 30
  Topic Match: no
  Availability: digital_open

Output:
{"course_code":"ARCH-7201","assignment_title":"Reading Assignment 3: Heavy Timber Joinery & Moisture Movement","total_items":3,"assigned_items_count":2,"total_assigned_pages":63,"estimated_reading_minutes":252,"items":[{"item_id":"MAT-01","title":"Glulam Splice Dynamics Under Cyclic Loading","material_type":"journal_article","page_count":18,"relevance_status":"core_required","assignment_decision":"include"},{"item_id":"MAT-02","title":"Medieval French Roof Framing Treatises","material_type":"monograph","page_count":45,"relevance_status":"supplementary","assignment_decision":"include"},{"item_id":"MAT-03","title":"General Survey of Modern Concrete Forms","material_type":"monograph","page_count":30,"relevance_status":"excluded","assignment_decision":"omit"}]}
