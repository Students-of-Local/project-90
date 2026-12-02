---
name: s0218
description: Report milestone status, days variance, and deliverable completion counts from a project status packet.
---

# Monitor Project Milestones and Deliverables (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with keys `project`, `milestones`. No fences, no prose.

```
{"project": "<project name>", "milestones": [{"milestone": "<name>", "status": "on_time|late|early", "days_variance": <integer>, "deliverables_complete": <integer>, "deliverables_total": <integer>}]}
```

## Steps

1. Copy the project name exactly, keeping its original capitalization.
2. For each milestone, in input order, copy its name exactly.
3. Compute days_variance = actual date minus planned date, in days. Positive means late, negative means early, zero means on time.
4. status: `on_time` when days_variance is exactly 0; `late` when days_variance is greater than 0; `early` when days_variance is less than 0.
5. Copy deliverables_complete and deliverables_total as written.
6. Do not add fields.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- A variance of 1 day is late, not on time.
- Keep every digit of any number with thousands separators.
- Do not invent milestones or deliverables that are not in the packet.

## Examples

### Example 1
Input:
Project: Riverside Depot Upgrade
Milestone: Design sign-off | Planned 2026-02-10 | Actual 2026-02-13 | Deliverables 4 of 5 complete
Milestone: Site survey | Planned 2026-03-01 | Actual 2026-03-01 | Deliverables 3 of 3 complete
Output:
{"project": "Riverside Depot Upgrade", "milestones": [{"milestone": "Design sign-off", "status": "late", "days_variance": 3, "deliverables_complete": 4, "deliverables_total": 5}, {"milestone": "Site survey", "status": "on_time", "days_variance": 0, "deliverables_complete": 3, "deliverables_total": 3}]}
