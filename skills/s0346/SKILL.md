---
name: s0346
description: Create or update technical documentation for a network installation or change as a structured record.
---

# Network Change Documentation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"change_type": "installation|modification|removal", "site": "...", "device": "...", "date": "...", "owner": "...", "summary": "...", "steps": ["..."]}

## Steps

1. Read the input.
2. Set change_type: "installation" for new installs, "modification" for updates or changes to an existing install, "removal" for removals.
3. Copy site, device, date, owner and summary exactly as written in the input.
4. Copy each performed step, in order, as a string in steps.
5. Output only the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed.
- Do not reword names, dates or device identifiers.
- Do not invent steps that the input does not state.

## Examples

### Example 1
Input: Installed new edge switch EdgeSw-4 at Harbor Lab on 2024-05-02, owner Tomas Reyes. Steps: rack it, connect uplink.
Output:
{"change_type": "installation", "site": "Harbor Lab", "device": "EdgeSw-4", "date": "2024-05-02", "owner": "Tomas Reyes", "summary": "Installed new edge switch EdgeSw-4.", "steps": ["rack it", "connect uplink"]}

### Example 2
Input: Modified firewall rule set on FW-2 at Central Depot, 2024-06-10, owned by Lee Okafor. Steps: update ACL, reload.
Output:
{"change_type": "modification", "site": "Central Depot", "device": "FW-2", "date": "2024-06-10", "owner": "Lee Okafor", "summary": "Modified firewall rule set on FW-2.", "steps": ["update ACL", "reload"]}
