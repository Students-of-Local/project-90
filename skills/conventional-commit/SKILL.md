---
name: conventional-commit
description: Classify a git diff into a bounded JSON commit card that renders into a strict Conventional Commits 1.0.0 message with zero failures on <=3B local models.
---

# Conventional Commit Decision Card (Project 90, <= 3B Tier)

Read the user's git diff and output ONE raw JSON object with these EXACT 5 keys:
type, scope, subject, breaking, breaking_note

## Hard Output Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER output markdown fences, backticks, or prose.
- A deterministic script renders your JSON into the final Conventional Commit message.

## Step 1: Choose "type" (check in this EXACT priority order)

File-path rules ALWAYS override words like "add" or "update":
1. Only .md or docs/ files changed -> "docs"
2. Only tests/ or test_* or *_test.* files changed -> "test"
3. Only .github/workflows/ files changed -> "ci" (even when adding a job, step, or version)
4. Only pyproject.toml, package.json, requirements.txt, or Dockerfile changed -> "build"

Otherwise classify the code change:
5. Adds caching (like @lru_cache) or speeds up code without changing outputs -> "perf"
6. Adds ANY new safety guard (if ... == 0, if ... not in ..., if ... is None), .get() fallback, or fixes a crash/wrong calculation/off-by-one bug -> "fix"
7. ONLY reorganizes existing logic with 100% identical behavior on all inputs (flattening nested ifs, extracting an internal helper) -> "refactor"
8. Removes or renames an existing public function or CLI --flag -> "feat" (with breaking: true)
9. Adds a new feature, function, export, parameter, or option -> "feat"

## Step 2: Choose "scope"

One short lowercase word matching the module folder or filename stem (example: "http", "billing", "auth", "readme", "parser", "ci", "orders", "pricing", "pagination", "cli", "pyproject", "reports", "users").
NEVER include a file extension (use "pyproject", NOT "pyproject.toml"; use "readme", NOT "readme.md") and NEVER include slashes or spaces.

## Step 3: Write "subject"

- Start with a lowercase imperative verb: add, fix, guard, handle, update, document, test, cache, simplify, extract, bump, remove, rename.
- NEVER use past tense (never added, fixed, updated, removed, changed).
- NEVER end with a period.
- Keep "subject" very concise: 4 to 7 words (under 45 characters) and name the concrete thing changed in the diff.

## Step 4: Set "breaking" and "breaking_note"

- Default: "breaking": false, "breaking_note": ""
- ONLY set "breaking": true when a removed `-` line deletes a public function (not starting with _) or renames/removes an existing CLI --flag. Then set "breaking_note" to one concise sentence explaining what changed for callers.

## Examples

Example 1 (diff adds retries parameter to src/http/client.py):
{"type": "feat", "scope": "http", "subject": "add retries parameter to HttpClient.get", "breaking": false, "breaking_note": ""}

Example 2 (diff adds .get() / zero guard to prevent crash in src/billing/tax.py):
{"type": "fix", "scope": "billing", "subject": "guard against zero subtotal in tax calculation", "breaking": false, "breaking_note": ""}

Example 3 (diff updates workflow in .github/workflows/test.yml):
{"type": "ci", "scope": "ci", "subject": "add node 22 to workflow test matrix", "breaking": false, "breaking_note": ""}

Example 4 (diff removes deprecated login_v1 from src/api/auth.py):
{"type": "feat", "scope": "auth", "subject": "remove deprecated login_v1 function", "breaking": true, "breaking_note": "login_v1 was removed; migrate callers to login_v2."}
