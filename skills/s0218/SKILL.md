---
name: s0218
description: Report milestone status and delivered-deliverable counts from a project status record.
---

# Monitor Project Milestones and Deliverables (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with keys `project`, `milestones`. Each milestone has `name`, `status`, `delivered_count`. No markdown fences, no prose.

```
{"project": "<project name>", "milestones": [{"name": "...", "status": "on_time|late|pending", "delivered_count": 0}]}
```

## Steps

1. Copy the project name exactly as stated.
2. For each milestone, in the order listed, copy its name exactly.
3. Set status by these cues:
   - "completed on time", "on time", "on schedule" -> `on_time`
   - "completed late", "late", "overdue" -> `late`
   - "pending", "not yet started", "in progress" -> `pending`
4. Set `delivered_count` to the number of deliverables stated as delivered (an integer).
5. Check: every milestone appears once, status is one of the three values, all integers are numbers not strings.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write delivered_count as a string like "3".
- Do not invent milestones or change their order.

## Examples

### Example 1
Input: Project "Harbor Upgrade". Milestone "Design sign-off" completed on time with 3 deliverables delivered. Milestone "Integration test" completed late with 1 deliverable delivered.
Output:
{"project": "Harbor Upgrade", "milestones": [{"name": "Design sign-off", "status": "on_time", "delivered_count": 3}, {"name": "Integration test", "status": "late", "delivered_count": 1}]}
