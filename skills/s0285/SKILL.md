---
name: s0285
description: Produce a structured design-documentation record (design specification and installation instructions) for a described computer system.
---

# System Design Documentation (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"system_name": "<name>", "design_specification": {"component_count": <integer>, "components": [{"name": "<name>", "version": "<version>"}]}, "installation_steps": ["<step>"]}

Do not wrap the output in markdown fences. Do not add prose before or after the JSON.

## Steps

1. Read the input. Find the system name, the list of components with their versions, and the ordered installation steps.
2. Copy the system name exactly as written.
3. List every component in the order given, with its name and version exactly as written.
4. Set component_count to the number of components listed.
5. Copy each installation step exactly as written, in the same order.
6. Check: every component appears once; component_count equals the list length; no invented fields.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent components, versions or steps that are not in the input.
- Do not reorder components or installation steps.
- Do not write component_count as a string.

## Examples

### Example 1
Input:
System: Edge Gateway Alpha. Components: Controller board v2.1; Network module v4.0. Installation: Mount the controller board. Connect the network module.
Output:
{"system_name": "Edge Gateway Alpha", "design_specification": {"component_count": 2, "components": [{"name": "Controller board", "version": "2.1"}, {"name": "Network module", "version": "4.0"}]}, "installation_steps": ["Mount the controller board.", "Connect the network module."]}
