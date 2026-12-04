---
name: s0719
description: Read an AV equipment fault log plus repair policy, decide which repairs are major, and output a JSON notice list for the supervisor.
---

# Notify Supervisor of Major Equipment Repairs (Project 90, <= 3B Tier)

You get a fault or repair log for audio/video equipment. It has a policy line
(major-repair dollar threshold), a supervisor name, and one line per unit.
Decide for each unit whether it is a MAJOR repair (supervisor must be notified).

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words.

{"supervisor": "<name>", "overall": "<overall>", "notify_count": <number>,
 "items": [{"equipment": "<label>", "decision": "<decision>", "reason": "<reason>", "priority": "<priority>"}]}

Allowed values (exact text):
- overall: `notify_supervisor` or `no_notice_needed`
- decision: `notify_supervisor` or `no_notice`
- reason: `cost_at_or_over_threshold`, `vendor_service_required`, `cost_and_vendor`, `not_major`
- priority: `urgent`, `routine`, `none`

## Steps

1. Copy the supervisor name exactly as written (keep capital letters). No title.
2. Find the dollar threshold in the policy line. Remove `$` and commas, keeping
   every digit: `$12,500` becomes 12500, `$5,000` becomes 5000.
3. Make one entry in `items` for EVERY log line, in the same order as the log.
   Copy the equipment label exactly as written (keep capitals, room, model text).
4. For each line take the repair estimate as a plain number (remove `$` and commas).
5. Cost test: is the estimate >= threshold? Equal COUNTS as yes
   ("at or over"). Example: 5000 vs threshold 5000 is yes. 4999 is no.
6. Vendor test: does the line say the repair needs the manufacturer, factory,
   depot or a vendor ("factory depot", "manufacturer service", "send to vendor")? Yes/no.
   In-house work (bench repair, reseat, cable swap, recalibrate) is no.
7. Set `reason`:
   - cost yes and vendor yes -> `cost_and_vendor`
   - cost yes only -> `cost_at_or_over_threshold`
   - vendor yes only -> `vendor_service_required`
   - both no -> `not_major`
8. Set `decision`: `no_notice` if reason is `not_major`, else `notify_supervisor`.
9. Set `priority` (only the unit status matters here):
   - reason `not_major` -> `none`
   - major and the unit is down / dead / out of service -> `urgent`
   - major and the unit is working or degraded/intermittent -> `routine`
10. `notify_count` = how many items have decision `notify_supervisor` (a number, not text).
11. `overall` = `notify_supervisor` if notify_count is 1 or more, else `no_notice_needed`.
12. Re-read: item count equals log line count; every value is from the allowed lists.

## Traps (Do Not Do These)

- A cheap estimate is still major when the vendor/manufacturer must repair it.
- A big estimate is major even when the unit still works (priority routine).
- A unit being down does NOT make it major by itself. Cost or vendor decides.
- Do not skip units that are not major; they get `no_notice`, `not_major`, `none`.
- Do not reorder, rename or shorten equipment labels.
- Do not write notify_count as "2" in quotes. Write 2.
- Do not add fields such as costs, dates or notes.

## Example 1

Input:
EASTGATE BROADCAST CENTER - Equipment Fault Log
Policy: a repair is major when the estimate is $5,000 or more, or when the unit must go to the manufacturer. Report major repairs to supervisor Dana Whitlock.
1. Studio B Mixing Console - channel strip 12 crackles; still working; in-house reseat; est $350
2. Camera 3 Sensor Block - no picture; down; factory depot repair; est $2,800
3. Lobby Display Wall - controller degraded; in-house swap; est $5,000

Work: threshold 5000.
1: 350 < 5000 no; in-house no -> not_major, no_notice, none.
2: 2800 < 5000 no; factory depot yes -> vendor_service_required; down -> urgent.
3: 5000 >= 5000 yes; in-house no -> cost_at_or_over_threshold; degraded -> routine.

Output:
{"supervisor": "Dana Whitlock", "overall": "notify_supervisor", "notify_count": 2, "items": [{"equipment": "Studio B Mixing Console", "decision": "no_notice", "reason": "not_major", "priority": "none"}, {"equipment": "Camera 3 Sensor Block", "decision": "notify_supervisor", "reason": "vendor_service_required", "priority": "urgent"}, {"equipment": "Lobby Display Wall", "decision": "notify_supervisor", "reason": "cost_at_or_over_threshold", "priority": "routine"}]}

## Example 2

Input:
Harbor Supply Co Arena - AV shop repair queue
Major repair limit: $12,000. Escalate to Luis Okafor.
Rack 2 Audio Router: intermittent; bench repair; $900.50
Scoreboard Video Processor: out of service; manufacturer service; $14,250

Output:
{"supervisor": "Luis Okafor", "overall": "notify_supervisor", "notify_count": 1, "items": [{"equipment": "Rack 2 Audio Router", "decision": "no_notice", "reason": "not_major", "priority": "none"}, {"equipment": "Scoreboard Video Processor", "decision": "notify_supervisor", "reason": "cost_and_vendor", "priority": "urgent"}]}

## Example 3 (nothing major)

Input:
North Hall Stage - fault list. Major repair = $8,000 or more or vendor-only repair. Notify Priya Raman.
Wireless Mic Receiver 4: working; cable swap; $120

Output:
{"supervisor": "Priya Raman", "overall": "no_notice_needed", "notify_count": 0, "items": [{"equipment": "Wireless Mic Receiver 4", "decision": "no_notice", "reason": "not_major", "priority": "none"}]}
