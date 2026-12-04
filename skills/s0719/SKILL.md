---
name: s0719
description: Read an audio/video equipment fault log and repair policy, decide which repairs are major, and say which supervisor must be notified and how urgently.
---

# Notify Supervisors of Major Equipment Repairs (Project 90, <= 3B Tier)

Input: a fault log (one entry per equipment item) plus a policy line giving the cost limit for a major repair.
Output: one JSON object. Raw JSON only. No ``` fences, no extra words.

## Output Format

{"notices": [{"equipment": "<name>", "supervisor": "<name>", "decision": "<value>"}]}

- One entry per log item, in the SAME ORDER as the log. Never skip or add items.
- equipment and supervisor: copy character for character, same capitalization, from that item.
- decision is exactly one of: notify_urgent, notify_routine, no_notice.

## Steps

1. Find the policy cost limit (a dollar number, e.g. 1500). Remove the $ sign and commas, keep every digit: 2,500 becomes 2500.
2. For each log item, read four things: equipment name, supervisor name, estimated cost, work type, and whether it is in service.
3. Decide if the repair is MAJOR. It is major if EITHER is true:
   - estimated cost is greater than OR EQUAL TO the limit (cost equal to the limit IS major), or
   - the work type is a whole-unit replacement (words like "unit replacement", "beyond repair", "replace the whole unit").
4. Work types that are NOT major by themselves: adjustment (adjust, recalibrate, re-seat and clean), part swap (swap part, replace cable, replace fuse, replace lamp), component repair (bench repair, rewind motor). "Replace cable" is only a small part, it is NOT a whole-unit replacement. Only their cost can make them major.
5. Pick decision:
   - not major -> no_notice
   - major AND the item is out of service ("out of service", "pulled from use") -> notify_urgent
   - major AND the item is still in service ("still in service", "usable") -> notify_routine
6. Being out of service alone does NOT make a repair major. A cheap out-of-service item is no_notice.
7. Write the JSON. Check: same number of entries as log items, same order, names copied exactly.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change names (keep Capitalization, e.g. Main Stage Mixer, Camera Rig North).
- Do not drop the asset-less name: copy the equipment name only, as the log writes it.
- Do not treat cost equal to the limit as below it.
- Do not reorder items by priority.
- Do not add fields such as cost or reason.

## Example

Input:
Repair policy: a repair is major when the estimate is USD 1500 or more, or the unit must be replaced.
Fault log:
1. Main Stage Mixer | Supervisor: Dana Ortiz | Fault: dead channel strip | Work: unit replacement | Estimate: USD 4200 | Status: out of service
2. Hall B Projector | Supervisor: Lee Park | Fault: flicker | Work: swap part (lamp) | Estimate: USD 180 | Status: still in service
3. Camera Rig North | Supervisor: Dana Ortiz | Fault: pan motor noise | Work: bench repair | Estimate: USD 1500 | Status: still in service
4. Rack Amp Two | Supervisor: Lee Park | Fault: hum | Work: adjustment | Estimate: USD 60 | Status: out of service

Reasoning: limit 1500. Item 1 replacement, major, out of service -> notify_urgent. Item 2 small part, 180 < 1500 -> no_notice. Item 3 cost 1500 equals the limit, major, in service -> notify_routine. Item 4 cheap adjustment, not major -> no_notice.

Output:
{"notices": [{"equipment": "Main Stage Mixer", "supervisor": "Dana Ortiz", "decision": "notify_urgent"}, {"equipment": "Hall B Projector", "supervisor": "Lee Park", "decision": "no_notice"}, {"equipment": "Camera Rig North", "supervisor": "Dana Ortiz", "decision": "notify_routine"}, {"equipment": "Rack Amp Two", "supervisor": "Lee Park", "decision": "no_notice"}]}
