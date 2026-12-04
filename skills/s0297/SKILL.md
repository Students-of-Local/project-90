---
name: s0297
description: Read a web operations log and decide, for every ticket, which notice (problem, resolution, change, update) goes to site users, by which channel, and how urgently.
---

# Web Site User Notices (Project 90, <= 3B Tier)

Input: a web operations log (incidents, planned changes, releases) for one web site.
Output: ONE JSON object. No markdown fences. No extra words before or after.

## Output Format

{"site":"<site name>","notices":[
{"ticket":"<id>","system":"<system>","notice_type":"<enum>","channel":"<enum>","urgency":"<enum>"}
]}

One object in `notices` for EVERY ticket in the log, in the same order as the log. Never skip or reorder a ticket.
Use exactly these five keys per notice. Nothing else.

## Steps

1. Copy the site name character for character (keep capitals, e.g. `Harbor Supply Co Portal`).
2. For each ticket line, copy `ticket` (e.g. `INC-4012`) and `system` (e.g. `Checkout service`) character for character.
3. Find three things on that line:
   - KIND: what is the line about?
   - AUDIENCE: who sees it?
   - IMPACT: what do users experience?
4. Use the table below to fill `notice_type`, `channel`, `urgency`.

### KIND (pick one)
- incident_open: problem is still going on (words: Investigating, open incident, ongoing).
- incident_resolved: problem is fixed (words: Resolved, fix confirmed).
- planned_change: maintenance or change in the future (words: Scheduled change, planned maintenance).
- released_update: change already live (words: Deployed, released).

### AUDIENCE (pick one)
- public: customers can see or use it (words: customer-facing, public site).
- internal: staff only (words: internal only, staff tools).

### IMPACT (pick one)
- outage: users could not use it at all (full outage, site down).
- degraded: users could use it but it was slow or broken in part (degraded, slow).
- none: users noticed nothing (no user impact, no disruption).

## Decision table (apply the FIRST rule that matches)

1. AUDIENCE internal (any kind, any impact) -> notice_type `no_notice`, channel `none`, urgency `none`.
2. KIND incident_open:
   - impact none -> `no_notice`, `none`, `none`.
   - else notice_type `problem_alert`, urgency `immediate`. Channel: outage -> `email_and_banner`; degraded -> `status_banner`.
3. KIND incident_resolved:
   - impact none -> `no_notice`, `none`, `none`.
   - else notice_type `resolution_notice`, urgency `same_day`. Channel: outage -> `email_and_banner`; degraded -> `status_banner`. (Impact here is what users had during the problem.)
4. KIND planned_change (public): notice_type `change_announcement`, urgency `advance`. Channel: outage -> `email_and_banner`; degraded -> `status_banner`; none -> `release_notes`.
   (A planned change with impact none is STILL announced, in release notes.)
5. KIND released_update (public): notice_type `update_notice`, channel `release_notes`, urgency `routine`, whatever the impact.

Allowed words only:
- notice_type: problem_alert, resolution_notice, change_announcement, update_notice, no_notice
- channel: email_and_banner, status_banner, release_notes, none
- urgency: immediate, same_day, advance, routine, none

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add fields such as dates, summaries or messages.
- Do not drop internal-only tickets: output them with `no_notice`.
- Do not change capitalization or spelling of site, ticket or system.
- An internal ticket is `no_notice` even if the impact is outage.
- An open incident with impact none is `no_notice`, but a planned change with impact none is `change_announcement`.
- Log lines can be messy (extra times, notes, odd order of columns). Read each line for its ticket id, system, kind, audience, impact.

## Example

Input:
Web Ops Log - Harbor Supply Co Portal
1. INC-4012 | Checkout service | Investigating since 09:10 | customer-facing | full outage
2. INC-4009 | Order search | Resolved 14:40, fix confirmed | customer-facing | slow responses (degraded)
3. CHG-221 | Staff wiki | Scheduled change, Sat 22:00 | internal only | no user impact
4. REL-87 | Mobile app | Deployed v5.2 | customer-facing | no disruption
5. CHG-230 | Login page | planned maintenance Sun 01:00 | public site | site down for 30 min

Output:
{"site":"Harbor Supply Co Portal","notices":[
{"ticket":"INC-4012","system":"Checkout service","notice_type":"problem_alert","channel":"email_and_banner","urgency":"immediate"},
{"ticket":"INC-4009","system":"Order search","notice_type":"resolution_notice","channel":"status_banner","urgency":"same_day"},
{"ticket":"CHG-221","system":"Staff wiki","notice_type":"no_notice","channel":"none","urgency":"none"},
{"ticket":"REL-87","system":"Mobile app","notice_type":"update_notice","channel":"release_notes","urgency":"routine"},
{"ticket":"CHG-230","system":"Login page","notice_type":"change_announcement","channel":"email_and_banner","urgency":"advance"}
]}

Why line 3: internal only -> rule 1. Why line 4: released_update -> rule 5. Why line 5: planned_change, outage -> rule 4.

## Final check before answering

- Same number of notices as tickets in the log, same order.
- Every value is one of the allowed words above.
- Output is only the JSON object.
