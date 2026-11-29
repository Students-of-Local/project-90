---
name: branch-name-gen
description: Extract ticket type, ID, and title into a compact JSON card that renders into a valid kebab-case git branch name on <=3B local models.
---

# Ticket to Git Branch Card (Project 90, <= 3B Tier)

Extract the active ticket fields into ONE raw JSON object with keys in this EXACT order:
type, ticket_id, title

## Output Contract

- Output ONLY one raw JSON object starting with { and ending with }.
- Keep keys in exact order: type, ticket_id, title.
- A deterministic renderer normalizes casing, Unicode, kebab-case, and 64-character word-boundary truncation.

## Step 1: Resolve Updates and Noise

- Read past email headers, Slack timestamps, log prefixes, and metadata clutter.
- When a later note or correction updates type, ticket ID, or title, keep the final updated value.
- Skip related, blocked, parent, duplicate, or superseded ticket IDs and select only the active ticket ID.

## Step 2: Choose type

Pick ONE lowercase value from: feat, fix, hotfix, docs, refactor, test, chore.
Use the active ticket label or primary intent in this priority order:
1. Explicit hotfix or emergency production fix -> hotfix
2. Bug, defect, crash, error, or broken behavior -> fix
3. Documentation, README, or API guide -> docs
4. Unit, integration, or QA test additions -> test
5. Internal code cleanup or restructuring -> refactor
6. Dependency bump, CI, build, or ops maintenance -> chore
7. New feature, enhancement, or user capability -> feat

## Step 3: Extract ticket_id and title

- ticket_id: copy the active alphanumeric ticket key (such as ALP-104 or ZEB_77) or bare ticket digits (such as 319 from #319 or Ticket 319).
- title: copy the active issue title verbatim as plain text, stripping only surrounding quotes, bracket tags, or a leading ticket ID prefix. Keep every title word intact so the renderer produces the exact slug.

## Examples

Example 1 Input:
[ALP-104] Type: Feature
Summary: Add webhook signature verification middleware
Related: ALP-91 | Assignee: Jordan Patel

Example 1 Output:
{"type": "feat", "ticket_id": "ALP-104", "title": "Add webhook signature verification middleware"}

Example 2 Input:
Issue ZEB-62 | Kind: Bug | Title: Fix sidebar collapse state
Update from Morgan Chen: Actually move to ZEB-77, change type to hotfix, and set title to Fix façade menu freeze on café locale

Example 2 Output:
{"type": "hotfix", "ticket_id": "ZEB-77", "title": "Fix façade menu freeze on café locale"}

Example 3 Input:
Labels: documentation, cli
Ticket: #319
Subject: Document CLI flag precedence for profile export

Example 3 Output:
{"type": "docs", "ticket_id": "319", "title": "Document CLI flag precedence for profile export"}
