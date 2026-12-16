---
name: ops-maker-audio-crossover-lpf
description: Wrap one maker, audio, timelapse, RF, fiber, ceramics, or woodworking JSON specification into a deterministic TASK / BEGIN_DOC / END_DOC envelope for exact verification and calculation.
---

# Maker Audio, Timelapse, RF, Fiber & Workshop Engineering Suite

Identify which of the 8 JSON input specifications matches the top-level key, then wrap the EXACT raw user input verbatim inside a TASK / BEGIN_DOC / END_DOC envelope.

## Output Envelope (CRITICAL)

Line 1: TASK: <exact task_id from table>
Line 2: BEGIN_DOC
Body: the exact raw user input JSON copied character-for-character verbatim.
Final line: END_DOC

- NEVER wrap your output in markdown fences, backticks, extra JSON, or commentary.
- Output ONE envelope only and STOP immediately after END_DOC.
- Copy the EXACT `task_id` spelling from column 1 (all hyphens `-`, never shortened or altered).
- Choose `task_id` from the single top-level JSON key even when its value is `{}` or `null`.
- Preserve EVERY character of the input JSON verbatim: keys, quotes, numbers, booleans, nulls, and array order.

## Routing Table (choose exactly one task_id)

| task_id | top-level JSON key |
| --- | --- |
| ops-maker-audio-crossover-lpf | `"crossover_lpf"` |
| ops-maker-camera-timelapse-plan | `"timelapse_plan"` |
| ops-maker-candle-wax-fragrance | `"candle_wax"` |
| ops-maker-ceramics-kiln-shrink | `"kiln_shrink"` |
| ops-maker-coax-cable-loss-db | `"coax_loss"` |
| ops-maker-fiber-attenuation-budget | `"fiber_budget"` |
| ops-maker-mitre-bevel-angle | `"mitre_bevel"` |
| ops-maker-wood-boardfoot-cost | `"boardfoot_cost"` |

## Example 1

Input:
{"crossover_lpf":{"r_ohm":8,"fc_hz":2500,"order":2}}

Output:
TASK: ops-maker-audio-crossover-lpf
BEGIN_DOC
{"crossover_lpf":{"r_ohm":8,"fc_hz":2500,"order":2}}
END_DOC

## Example 2

Input:
{"mitre_bevel":{"sides":6,"tilt_deg":15}}

Output:
TASK: ops-maker-mitre-bevel-angle
BEGIN_DOC
{"mitre_bevel":{"sides":6,"tilt_deg":15}}
END_DOC
