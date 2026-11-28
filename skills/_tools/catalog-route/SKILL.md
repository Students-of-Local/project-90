---
name: catalog-route
description: Tool skill for <=3B local models to discover and select the right Project 90 catalog entry id (or no_match) using the deterministic BM25 router.
---

# Project 90 Catalog Route Tool (Tool Skill — Not a Certified Task Skill)

Use this procedure whenever a user asks for a repetitive task and you need to pick the matching Project 90 catalog entry.

## Steps

1. Query the deterministic BM25 retriever with a short description of the task:
   `p90 route "<task description>" -k 5 --json`
2. Inspect the returned `candidates` list (up to 5 entries, each with `id`, `domain`, `name`, `description`, `status`, and `score`).
3. Verify whether one candidate's `name` and `description` genuinely matches the core job requested:
   - If YES, output ONLY one raw JSON object: `{"id": "<exact candidate id>"}`
   - If NO candidate matches (or `no_match` is true and none of the candidates fit), output ONLY: `{"id": "no_match"}`
4. Never invent an entry `id` that was not returned in `candidates`.
5. Once an entry `id` is selected, inspect its full agent-actionable contract with `p90 catalog show <id>` before running it.
