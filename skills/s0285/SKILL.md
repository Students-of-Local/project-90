---
name: s0285
description: Turn a system description into a JSON design spec with ordered installation instructions.
---

# Document Design Specifications and Installation Instructions (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys and no others:

{"system_name": "<string>", "design_summary": "<string>", "components": ["<string>", ...], "installation_steps": ["<string>", ...]}

No markdown fences. No prose before or after the JSON.

## Steps

1. Read the input. Note the system name, every component named, and every setup action.
2. system_name: copy the system name exactly as written in the input.
3. design_summary: one sentence stating what the system does and its main components.
4. components: list each component named in the input, one string per component, in input order. Do not add components that are not in the input.
5. installation_steps: list each setup action as one imperative sentence, in the order it must happen. Start each with a verb (Install, Configure, Connect, Verify, Start).
6. Check that every list is an array of strings and that the object has exactly the four keys.

## Traps (Do Not Do These)

- Do not wrap the JSON in ``` fences.
- Do not add keys such as "notes" or "version".
- Do not invent component names, versions or steps not present in the input.
- Do not put numbers in as strings unless the input writes them that way.
- Do not reorder installation steps.

## Examples

### Example 1
Input:
System: Harbor Lite. It has a db node and an api node. Install the database on the db node first, then configure the api node to point at it, then start both services.
Output:
{"system_name": "Harbor Lite", "design_summary": "Harbor Lite is a two-node system with a database node and an API node.", "components": ["db node", "api node"], "installation_steps": ["Install the database on the db node.", "Configure the api node to point at the database.", "Start both services."]}

### Example 2
Input:
System: Pine Ledger. Components are a cache and a worker. Connect the worker to the cache, then verify the connection.
Output:
{"system_name": "Pine Ledger", "design_summary": "Pine Ledger is a system with a cache and a worker.", "components": ["cache", "worker"], "installation_steps": ["Connect the worker to the cache.", "Verify the connection."]}
