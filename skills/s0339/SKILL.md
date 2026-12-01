---
name: s0339
description: Produce a JSON object naming the network type, equipment, purpose, and configuration parameters for a LAN/WAN installation or test.
---

# Configure LAN/WAN Parameters (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with exactly these keys, no markdown fences, no extra prose:

{"network_type": "LAN" | "WAN" | "LAN and WAN", "equipment": [...], "purpose": "installation" | "testing" | "installation and testing", "parameters": [{"name": "...", "value": "..."}]}

## Steps

1. Identify the network scope named in the request: LAN, WAN, or both.
2. List every equipment type named, using only: hub, router, switch, controller, multiplexer, other.
3. Identify the purpose: installation, testing, or both.
4. Copy each parameter name and value exactly as written in the input.
5. Check every key is present and no extra keys exist.

## Traps

- Do not wrap output in ``` fences.
- Do not invent parameters not stated in the input.
- Do not change parameter values.

## Example

Input: Set up a LAN with a switch and router for installation. VLAN ID 20, subnet mask 255.255.255.0.
Output: {"network_type": "LAN", "equipment": ["switch", "router"], "purpose": "installation", "parameters": [{"name": "VLAN ID", "value": "20"}, {"name": "subnet mask", "value": "255.255.255.0"}]}
