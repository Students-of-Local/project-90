---
name: s1134
description: Read a desktop-publishing monitor review log (screen values, job instructions, reviewer feedback) and output JSON saying which lines need layout modifications.
---

# Monitor Review: Decide Modifications (Project 90, <= 3B Tier)

You are a desktop publisher viewing the proof monitor. For each log line you compare
what the monitor SHOWS with what the instructions REQUIRE, then read the reviewer
FEEDBACK, then decide whether to modify the layout.

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words.

{"job_title":"<title>","items":[{"item_id":"<id>","action":"<action>","change":"<change>"}],"modification_count":<integer>,"job_status":"<status>"}

- job_title: copy the job title exactly, character for character, same capitals.
- items: ONE entry per log line, in the same order as the log. Never skip or reorder.
- item_id: copy exactly (example `P3-02`).

## Steps (do them for every line, in order)

1. Copy the item_id.
2. Find the property: image resolution (ppi), margin (mm), font size (pt) or bleed (mm).
3. Find the SHOWN number (what the monitor shows) and the REQUIRED number (what the instructions say). Compare them as numbers: 12.5 is not 12.
4. Decide SPEC_OK (yes or no):
   - image resolution (ppi): yes when shown is the same or HIGHER than required.
   - bleed (mm): yes when shown is the same or HIGHER than required.
   - margin (mm): yes ONLY when shown is exactly equal to required.
   - font size (pt): yes ONLY when shown is exactly equal to required.
   - Exception: if the stage is draft (rough layout, FPO) and the property is image resolution, SPEC_OK is yes always (low-res placeholder images are allowed in a draft). Other properties at draft follow the rules above.
5. Read the feedback: approved, change requested, or no comment.
6. Pick the action:
   - SPEC_OK is no -> `modify_to_spec` (even if the reviewer approved it).
   - SPEC_OK is yes and feedback is change requested -> `modify_per_feedback`.
   - Otherwise (SPEC_OK yes and feedback approved or no comment) -> `keep`.
7. Pick the change from the property (only when the action is not keep):
   - image resolution -> `replace_image`
   - margin -> `adjust_margin`
   - font size -> `change_font_size`
   - bleed -> `extend_bleed`
   - When the action is `keep`, change is `none`.
8. After all lines: modification_count = number of lines whose action is not `keep`.
9. job_status = `needs_revision` if modification_count is 1 or more, else `ready_for_output`.

## Traps (Do Not Do These)

- Do not say keep just because the reviewer approved: a spec failure still gets `modify_to_spec`.
- Do not treat a higher ppi or bigger bleed as a failure. Only margin and font size need an exact match.
- Do not apply the draft exception to margin, font size or bleed.
- Do not invent item ids, drop lines, or change their order.
- modification_count is a plain number (3), not text.
- Do not wrap the answer in ``` fences.

## Example

Input:
Proof monitor review log - Harbor Supply Co Spring Catalog
P2-01 | p.2 | Hero photo | first proof | image resolution (ppi) | monitor 240 | instructions 300 | reviewer: approved
P2-02 | p.2 | Body text | first proof | body type size (pt) | monitor 10 | instructions 10 | reviewer: change requested
P3-01 | p.3 | Banner | draft | image resolution (ppi) | monitor 72 | instructions 300 | reviewer: no comment
P3-02 | p.3 | Cover edge | final proof | bleed (mm) | monitor 5 | instructions 3 | reviewer: approved
P4-01 | p.4 | Text block | final proof | inside margin (mm) | monitor 12.5 | instructions 12 | reviewer: approved

Work:
- P2-01: ppi 240 < 300, not draft -> SPEC_OK no -> modify_to_spec, replace_image.
- P2-02: 10 = 10 -> SPEC_OK yes; change requested -> modify_per_feedback, change_font_size.
- P3-01: draft + image ppi -> SPEC_OK yes; no comment -> keep, none.
- P3-02: bleed 5 >= 3 -> SPEC_OK yes; approved -> keep, none.
- P4-01: margin 12.5 is not 12 -> SPEC_OK no -> modify_to_spec, adjust_margin.
- 3 modifications -> needs_revision.

Output:
{"job_title":"Harbor Supply Co Spring Catalog","items":[{"item_id":"P2-01","action":"modify_to_spec","change":"replace_image"},{"item_id":"P2-02","action":"modify_per_feedback","change":"change_font_size"},{"item_id":"P3-01","action":"keep","change":"none"},{"item_id":"P3-02","action":"keep","change":"none"},{"item_id":"P4-01","action":"modify_to_spec","change":"adjust_margin"}],"modification_count":3,"job_status":"needs_revision"}

## Before answering

Check: one entry per log line; every `keep` has change `none`; every non-keep has a real change; the count matches; the status matches the count.
