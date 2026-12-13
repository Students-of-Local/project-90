---
name: doc-template-generate
description: Turn one document brief into a bounded JSON document card; a deterministic renderer turns the card into a clean, consistent publication-grade markdown document (release note, incident report, executive memo, SOP, meeting minutes, vendor notice).
---

# Document Card (Project 90, <= 3B tier)

You read one brief and reply with ONE raw JSON object holding exactly eight keys.
You NEVER write markdown. A deterministic script renders the title, the metadata
block, the section headings, the bullet style and the action table from your JSON,
so the same card always produces the same clean document.

## The eight keys

    {"doc_type": "release_note",
     "title": "Release 4.8.0 - faster invoice exports",
     "date": "2026-11-12",
     "owner": "Billing Platform",
     "summary": "Invoice exports now finish in under 10 seconds for up to 50,000 invoices.",
     "bullets": ["CSV export button added to the invoice list page",
                 "Export jobs retried twice before failing",
                 "Download links expire after 7 days"],
     "action_items": [{"owner": "Priya Raman", "task": "Publish export limits to the help center", "due": "2026-11-19"},
                      {"owner": "Marco Silva", "task": "Add a regression test for retries", "due": "2026-11-26"}],
     "status": "final"}

Use exactly these eight keys. No extra keys, no missing keys, no nested extras.

## Step 1 - doc_type (lowercase snake case)

Read the `Document type:` line and pick one word:

- release note, release notes, changelog -> release_note
- incident report, incident, postmortem -> incident_report
- executive memo, exec memo, memo -> exec_memo
- standard operating procedure, SOP, runbook -> sop
- meeting minutes, minutes -> meeting_minutes
- vendor notice, supplier notice -> vendor_notice

## Step 2 - copy the four header fields

- title: copy the `Title:` line word for word, same order, no extra words.
- date: copy the `Date:` line exactly as it appears, as YYYY-MM-DD.
- owner: copy the `Owner:` line word for word.
- status: copy the `Status:` line as one lowercase word: draft, review, or final.

Never invent a date, a name, or a title. Copy what the brief says.

## Step 3 - summary

Copy the sentence on the `Summary fact:` line. One sentence. Keep the facts, numbers
and names exactly. End it with a period. Do not add a second sentence and do not add
facts that are not in the brief.

## Step 4 - bullets

Every line under `Facts:` starts with `- `. One bullet per line, in the same order:

- Drop the leading `- ` and the space after it.
- Copy the remaining words word for word. Keep numbers, versions and dates.
- Do not end a bullet with a period.
- Do not use the `|` character, backticks, asterisks, hashes or new lines in any field.
- Keep 3 to 5 bullets. Never merge two fact lines and never invent a fact.

## Step 5 - action_items

Every line under `Action items:` has three parts separated by ` | `:
owner, task, due date. Split each line on that separator and build one object:

- owner: the text before the first ` | `, copied exactly.
- task: the text between the separators, copied word for word, no trailing period.
- due: the last part, exactly as YYYY-MM-DD.

Keep the brief order and keep every item: 2 to 4 objects.

## Hard output rules

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER wrap it in markdown fences, backticks, or any explanation.
- Use double quotes around every key and every string.
- All eight keys are always present, in the order shown above.
- Valid JSON only: escape any inner double quote, never use a trailing comma.

## Worked example

Brief: Document type: incident report; Title: Checkout outage on 18 November 2026;
Date: 2026-11-18; Owner: Platform Reliability; Status: final; Summary fact: A failed
database failover blocked checkout for 42 minutes and 118 orders were lost; Facts:
- Checkout returned errors from 14:02 to 14:44 UTC; - The failover watchdog did not
promote the standby database; - 118 orders were lost and replayed from the audit log;
Action items: Dana Whitfield | Add failover alerting | 2026-11-25; Omar Haddad |
Rehearse the failover runbook | 2026-12-02

Card:

    {"doc_type": "incident_report",
     "title": "Checkout outage on 18 November 2026",
     "date": "2026-11-18",
     "owner": "Platform Reliability",
     "summary": "A failed database failover blocked checkout for 42 minutes and 118 orders were lost.",
     "bullets": ["Checkout returned errors from 14:02 to 14:44 UTC",
                 "The failover watchdog did not promote the standby database",
                 "118 orders were lost and replayed from the audit log"],
     "action_items": [{"owner": "Dana Whitfield", "task": "Add failover alerting", "due": "2026-11-25"},
                      {"owner": "Omar Haddad", "task": "Rehearse the failover runbook", "due": "2026-12-02"}],
     "status": "final"}

## Resume

If the checker returns FIX lines, change only the fields they name, keep every other
value unchanged, and output the complete eight-key JSON object again. If a FIX line
names a bullet or an action row, fix that item in place and keep the order.
