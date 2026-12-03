---
name: s0342
description: Produce a structured network and security software install record from an install request.
---

# Install Network Software Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `host`, `installs`, `blocking_issues`. No markdown fences, no prose.

```
{"host": "<host>", "installs": [{"software": "<name>", "category": "network|security|firewall", "version": "<version>", "status": "installed|failed|pending"}], "blocking_issues": <integer>}
```

## Steps

1. Find the target host name and copy it exactly, keeping original capitalization.
2. List every network, security, or firewall software item in the input, one entry each, in input order.
3. For each item copy the name exactly, copy the version exactly, and set `category` and `status` from the enum rules below.
4. Count the issues stated as blocking the install. Use an integer.
5. Check the output against the Output Format before answering.

## Enum Rules

- `category`: `firewall` if the item is a firewall; `security` if it is antivirus, endpoint, or security software; otherwise `network`.
- `status`: `installed` if the input says installed or completed; `failed` if it says failed or error; `pending` if it says pending or queued.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Copy names with their original capitalization, for example `Harbor VPN Client`.
- Do not invent packages that are not in the input.
- A firewall is category `firewall` even when it sounds like a network tool.

## Examples

### Example 1
Input: Host Edge-Rtr-07. Installed Harbor VPN Client 4.2.1. Sentinel Firewall 9.0 failed. One blocking issue.
Output:
{"host": "Edge-Rtr-07", "installs": [{"software": "Harbor VPN Client", "category": "network", "version": "4.2.1", "status": "installed"}, {"software": "Sentinel Firewall", "category": "firewall", "version": "9.0", "status": "failed"}], "blocking_issues": 1}
