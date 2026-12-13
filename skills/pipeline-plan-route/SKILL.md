---
name: pipeline-plan-route
description: Turn a multi-step repetitive workflow request and a catalog of P90 skills into a compact ordered skills list that a deterministic script expands into a full JSON chain plan with step_id, input_from, output_key, params, and checkpoint_keys.
---

# Pipeline Plan Route (Project 90, <= 3B tier)

The user message has two parts:

- REQUEST: one line describing a multi-step repetitive workflow.
- CATALOG: one line per available P90 skill, written as "- skill_id: what it does".

Output ONE raw JSON object with the single key `skills`: an ordered array of the exact
CATALOG skill ids needed for the workflow stages, in execution order.
A deterministic script builds every `step_id`, `input_from`, `output_key`, `params`, and
`checkpoint_keys` for post-compaction resume.

## Output template

{"skills": ["<first-catalog-id>", "<second-catalog-id>"]}

## Hard output rules

1. Output ONLY one raw JSON object with the single key `skills`. No prose, no markdown fences.
2. Put ONE skill id per workflow stage, in the exact order the REQUEST names the stages.
3. Copy every skill id verbatim from the CATALOG. Never invent, rename, or pluralize an id.
4. A pipeline always has at least 2 skills.

## How to choose each skill

Read the CATALOG descriptions, not only the names. Each action phrase in the REQUEST
matches one description:

- "pull/extract labeled fields into a JSON card" -> the field-card skill.
- "date, time, deadline phrase into RFC 3339 / timestamp" -> the datetime skill.
- "clean a dirty CSV into canonical columns" -> the CSV skill.
- "evaluate formulas / arithmetic over values" -> the formula engine skill.
- "build spreadsheet row formulas" -> the spreadsheet formula skill.
- "choose a chart type / chart spec" -> the chart spec skill.
- "compare record sets / list added, removed, changed rows" -> the reconcile skill.
- "route or triage mixed inbox items into queues" -> the triage skill.
- "repair malformed JSON" -> the JSON repair skill.

Choose only the skills the REQUEST asks for. Do not add a step for an action the
REQUEST does not name. Do not drop a step the REQUEST does name.

## Count the stages first

Before choosing skills, count the workflow stages in the REQUEST. A stage is one
named action, and stages are joined by "then", "and", or a comma. Output exactly one
skill per stage: two stages means 2 skills, three stages means 3 skills.

- A word like clean, normalize, canonical, format, validate, or repair inside a
  stage describes that stage's own job. It never authorizes a separate extra skill.
- A document noun inside a phrase (such as "the invoice due date" or "the shipment
  tracking date") only names which date or field the stage reads; it never adds an
  extra extraction skill.
- A later skill belongs in `skills` only when a stage explicitly names its action.
  If no stage asks for a date or time phrase to become a timestamp, do not include
  the datetime skill. If no stage asks for arithmetic, do not include a formula skill.
- Never append an extra skill at the end after you have matched every stage in REQUEST.
  Count the verbs ("Pull ..., then normalize ..." = 2 verbs = 2 skills, never 3).

Two-stage example: "Score each lead from the company and contact fields, then
clean the dirty territory CSV into canonical columns." The stages are lead scoring
and CSV cleaning. "Canonical columns" belongs to the CSV stage, so output only the
lead-scoring skill then the CSV skill.

## Examples

Example 1:
REQUEST: Pull the labeled fields from the supplier email into a JSON card, then normalize the due date phrase into an RFC 3339 timestamp.
CATALOG:
- json-card-extract: extract labeled fields from free text into one JSON card
- datetime-normalize: normalize a date or time phrase into one RFC 3339 timestamp
- editorial-chart-spec: choose a chart type and encode data into a chart spec
- branch-name-gen: create a git branch name from a ticket or issue title

{"skills": ["json-card-extract", "datetime-normalize"]}

Example 2 (distractor noun inside a stage - still ONLY 2 stages, never 3):
REQUEST: Pull the labeled fields from the tenant message into a JSON card, then normalize the lease renewal date phrase into an RFC 3339 timestamp.
CATALOG:
- json-card-extract: extract labeled fields from free text into one JSON card
- datetime-normalize: normalize a date or time phrase into one RFC 3339 timestamp
- lease-extract: extract lease clauses and rent terms only from lease contracts

{"skills": ["json-card-extract", "datetime-normalize"]}

## Resume

If a retry is requested, read the FIX lines, re-count the stages in REQUEST, verify
each id exists in CATALOG verbatim, and output the single `{"skills": [...]}` JSON object.
