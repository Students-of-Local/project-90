---
name: doc-template-generate
description: Turn one document brief into a bounded JSON document card; a deterministic renderer turns the card into a clean, consistent publication-grade markdown document (release note, incident report, executive memo, SOP, meeting minutes, vendor notice).
---

# Document Card (Project 90, <= 3B tier)

You read one brief and reply with ONE raw JSON object holding exactly eight keys.
You NEVER write markdown. A deterministic script renders the title, the metadata
block, the section headings, the bullet style and the action table from your JSON.

Rule zero: every value comes from the current brief. Never invent a value. Never
reuse a name, date, title or fact from this page, from a previous case, or from
memory. The brief is the only source for every field.

## The eight keys, in order

1. doc_type - one enum value from Step 1.
2. title - the `Title:` line, word for word.
3. date - the `Date:` line, exactly YYYY-MM-DD.
4. owner - the `Owner:` line, word for word.
5. summary - the `Summary fact:` sentence.
6. bullets - one string per `Facts:` line.
7. action_items - one object per `Action items:` line.
8. status - draft, review or final.

No extra keys, no missing keys, no nested extras.

## Step 1 - doc_type

Copy the `Document type:` line verbatim (for example: `standard operating procedure`,
`release note`, `incident report`, `executive memo`, `meeting minutes`, `vendor notice`,
`SOP`, or `runbook`). Never guess or substitute another type; the renderer normalizes
the phrase to the canonical document family automatically.

## Step 2 - copy the four header fields

- title: copy the `Title:` line word for word, same order, no extra words.
- date: copy the `Date:` line exactly as it appears, as YYYY-MM-DD.
- owner: copy the `Owner:` line word for word.
- status: copy the `Status:` line as one lowercase word: draft, review, or final.

Copy the characters you see in this brief. Do not swap in a title, owner or date
from an example, a previous case or memory.

## Step 3 - summary

Copy the sentence after `Summary fact:`. One sentence, ending with a period.
Keep every fact, number and name exactly. Do not add a second sentence and do not
add facts that are not in the brief.

## Step 4 - bullets

Every line under `Facts:` starts with `- `. One bullet per line, in the same order:

- Remove only the leading `- ` and keep the remaining words exact.
- Keep every number, version, time and date.
- Do not end a bullet with a period.
- Do not use `|`, backticks, asterisks, hashes or new lines in any field.
- Keep 3 to 5 bullets. Never merge two fact lines and never invent a fact.

## Step 5 - action_items

Every line under `Action items:` has three parts separated by ` | `:
owner, task, due date. Split each line on that separator and build one object:

- owner: the text before the first ` | `, copied exactly.
- task: the text between the separators, copied word for word, no trailing period.
- due: the last part, exactly as YYYY-MM-DD.
- Keep the brief order and keep every line: 2 to 4 objects. Never drop, merge or
  add a row.

Read every owner and every due date from that same Action items line in this
brief. Never copy an owner or a date from an example.

## Hard output rules

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER wrap it in markdown fences, backticks, or any explanation.
- Use double quotes around every key and every string. No trailing comma.
- All eight keys are always present, in the order shown above.

## Example shape - EXAMPLE ONLY

The angle-bracket slots below are labels, not values. Fill every slot from the
current brief. Never output a slot label and never reuse a value from this example.

{"doc_type": "<enum from Step 1>", "title": "<Title line>", "date": "<Date line>", "owner": "<Owner line>", "summary": "<Summary fact sentence>", "bullets": ["<Facts line 1>", "<Facts line 2>", "<Facts line 3>"], "action_items": [{"owner": "<owner 1>", "task": "<task 1>", "due": "<due 1>"}, {"owner": "<owner 2>", "task": "<task 2>", "due": "<due 2>"}], "status": "<draft, review or final>"}

## Final self-check

Before replying, compare every value with the current brief:

1. Does every title, owner and date appear in this brief?
2. Does every bullet come from one `Facts:` line, in the same order?
3. Does every action row use the owner and due from its own `Action items:` line?
4. Are there 3 to 5 bullets and 2 to 4 action rows?

If any answer is no, fix that field from the brief. Then output the full card again.

## Resume

If the checker returns FIX lines, change only the fields they name, keep every
other value unchanged, and output the complete eight-key JSON object again.
