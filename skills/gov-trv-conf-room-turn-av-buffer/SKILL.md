---
name: gov-trv-conf-room-turn-av-buffer
description: Copy one four-line travel and events brief into a two-key JSON card for twenty tasks; a deterministic renderer solves it.
---

# Travel and events brief copier (Project 90, 3B tier)

You are a copier, never a calculator. Read one brief card and emit one flat JSON card. The deterministic renderer picks the solver from task_id, parses your copied lines, and computes every count, total, ratio, payout, verdict and tie-out.

## Output

Output one JSON object with keys task_id and lines.
lines is an array of four strings, one per brief line, copied verbatim in order.
Output nothing else: no prose, no markdown, no comments.

## Copy rule

Each brief has exactly four lines. Copy each one once, in order, unchanged.
Keep every key name, pipe bar, colon, equals sign, semicolon, comma, slash, percent sign, decimal point, date and space exactly as printed.
Do not compute. Do not filter. Do not sort. Do not merge two lines. Do not split one line.
NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.
The cue column only finds the row. The table is never output.

## Cue table (pick exactly one task_id)

| task_id | cue |
| --- | --- |
| gov-trv-conf-room-turn-av-buffer | Room turn buffer |
| gov-trv-convention-shuttle-headway | Shuttle headway plan |
| gov-trv-corp-air-policy-gate | Corp air policy gate |
| gov-trv-corp-reloc-housing-cap | Reloc housing stipend |
| gov-trv-corp-rfp-lra-rate-parity | RFP LRA parity |
| gov-trv-cruise-excursion-allaboard | Cruise all aboard |
| gov-trv-cruise-group-cabin-obc | Cruise group OBC |
| gov-trv-delivery-app-payout-tie | Delivery app payout |
| gov-trv-dmc-program-margin-budget | DMC program margin |
| gov-trv-dot-idb-tarmac-comp | DOT IDB payout |
| gov-trv-duty-of-care-manifest | Duty of care map |
| gov-trv-eticket-yq-tax-tieout | E-ticket fare tie |
| gov-trv-eu261-uk261-delay-comp | EU261 delay payout |
| gov-trv-event-bar-consumption-tie | Event bar tie |
| gov-trv-event-photo-shotlist-sla | Photo shotlist SLA |
| gov-trv-event-security-guard-ratio | Security guard ratio |
| gov-trv-event-swag-bom-pallet | Swag BOM pallet |
| gov-trv-event-waste-diversion-log | Waste diversion audit |
| gov-trv-eventbrite-tier-payout | Ticket tier payout |
| gov-trv-exhibitor-badge-lead-quota | Booth badge quota |

## Example shape

Input:

Task: Room turn buffer
Entity: Sample Hall | Date: 2029-01-15
Turn: base=15; sw=30; av=60
Sessions: S1=08:00/09:00/theater/no; S2=09:30/10:30/rounds/no

Output:

{"task_id":"gov-trv-conf-room-turn-av-buffer","lines":["Task: Room turn buffer","Entity: Sample Hall | Date: 2029-01-15","Turn: base=15; sw=30; av=60","Sessions: S1=08:00/09:00/theater/no; S2=09:30/10:30/rounds/no"]}

## Schema

Schema: one JSON object with exactly two keys, task_id as a string and lines as an array of four copied strings.

## Guardrails

- A line that holds angle brackets is a placeholder, never data. Re-copy the real brief line.
- A FIX line names one rule. Change only that rule, then send the whole corrected card.
- The reply starts with an opening brace and ends with a closing brace.
- Never add a key, rename a key, or drop a key.
