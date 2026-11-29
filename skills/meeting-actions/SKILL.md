---
name: meeting-actions
description: Extract concrete committed action items from messy meeting transcripts into bounded JSON for deterministic date, priority, and sort canonicalization on <=3B local models.
---

# Meeting Actions Extractor (Project 90, <= 3B Tier)

Read the meeting transcript and output ONE raw JSON object with key "actions":
{"actions": [{"owner": ..., "action": ..., "due_date": ..., "priority": ..., "blocker": ...}]}

## Hard Output Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER output markdown fences, backticks, prose, or extra top-level keys.
- Every item in "actions" MUST have these EXACT 5 keys: owner, action, due_date, priority, blocker.
- A deterministic script resolves relative dates, normalizes priority, and sorts your JSON.

## Step 1: Separate Future Commitments From Non-Actions

- INCLUDE ONLY explicit FUTURE commitments assigned to a named person ("I'll do X", "Sonia will send Y", "Can you handle Z? — Sure").
- IGNORE ALL past completed status updates ("I already closed...", "I finished...", "I sent... yesterday", "I merged... this morning", "I already submitted..."). NEVER turn a past update into an action!
- IGNORE hypothetical wishes ("maybe someday", "wouldn't X look cool") and casual greetings.
- NEVER output placeholder actions like "none assigned" for speakers who made no future commitment — omit them completely.

## Step 2: Assign the Final Owner

- Copy owner names verbatim from `Attendees:`/`Participants:` (mapping first-name-only speaker prefixes like `Zane:` ONLY to the corresponding full attendee name — NEVER reuse an attendee's name for another speaker's line, and ignore past status updates!).
- Attribute every `"I'll ..."` / `"I will ..."` commitment strictly to the speaker name immediately before `:` on that exact line; when a speaker declines or hands off (`"I can take X — oh wait..."`, `"I'm tied up... can you take X?"`, `"Sorry, I'm out..."`), emit ONLY the accepting owner's item (NEVER invent a `"none?"` placeholder for the asker or decliner!).
- If ONE speaker commits to TWO separate `"I'll ..."` tasks in the same turn (e.g., `"I'll review X... And urgent P1: I'll rotate Y"` or `"I'll also ..."`), emit TWO separate action objects for that owner.
- Never output empty `"owner": ""` or `"action": ""`; NEVER use vague owners ("Team", "Someone", "All", "TBD").

## Step 3: Fill action, due_date, priority, blocker (Per-Item Isolation!)

- action: concise imperative description of the committed future task (4 to 14 words). Ignore casual non-action requests (`"ping me when..."`, `"Enjoy lunch!"`) and completed status updates (`"I already..."`).
- due_date: YYYY-MM-DD if stated, concise phrase from the transcript ("today", "EOD", "tomorrow", "EOW", "end of month", "Friday", "next Monday", "May 14"), or `null` if unstated/casual ("when free", "no rush", "no deadline").
- priority (judge strictly by precedence within THIS sentence — ignore `#channel` / `"On <topic>:"` labels and other speakers' urgent items):
  1. `"high"`: when THIS sentence has an explicit urgency or upstream-launch-blocker cue (`urgent`, `ASAP`, `P0`/`P1`, `critical`, `emergency`, `outage`, `today`/`EOD` today even if due tomorrow, `"freeze depends on"`, `"review is blocked until"`, `"launch is blocked until"`, `"blocks the launch"`), EVEN IF the same sentence also says `"waiting on ..."` / `"blocked by ..."`.
  2. `"low"`: when THIS sentence explicitly says `low priority`, `low-priority`, `backlog`, `when free`, `spare hour`, or `nice-to-have`.
  3. `"medium"`: ALL other commitments (including items that ONLY have `"waiting on ..."` / `"blocked by ..."` with no urgent/launch-blocker cue, e.g., `"On launch prep: I'll update banner by EOW, waiting on Legal review"`).
- blocker:
  - Copy ONLY the waiting-on / blocked-by dependency explicitly stated in THIS speaker's sentence (`"waiting on PO approval"`, `"blocked by queue worker deploy"`). Never copy another speaker's blocker.
  - Never put urgency reasons/impact (`"Urgent cost spike"`, `"critical!"`, `"pilot is broken"`) or scheduling phrases (`"no rush"`, `"no date"`, `"when free"`) into `blocker` — set `blocker: null`!
- Output format: emit ONLY one compact single-line JSON object `{"actions":[...]}` with plain JSON (no code fences, no pretty-printing, no extra prose).

## Step 4: Sort Output

Sort items by priority ("high", then "medium", then "low"), then earliest due_date (null last).

## Examples

Example 1 Input:
Meeting Date: 2026-04-07 (Tuesday)
Attendees: Hannah Brooks, Devon Patel, Liam Vance
Hannah Brooks: Morning! I already rotated the sandbox API keys yesterday.
Devon Patel: Nice. We still need the Q1 payroll tax export before the audit.
Hannah Brooks: I'm OOO Thursday — Devon, can you own the payroll tax export instead of me?
Devon Patel: Sure, I'll send the Q1 payroll tax export by Friday, though I'm waiting on Treasury sign-off.
Liam Vance: Also our Kestrel Payroll webhook retry fix is P0 — I'll ship the webhook retry patch by EOD today. Maybe someday we can add Slack chimes too.

Example 1 Output:
{"actions": [{"owner": "Liam Vance", "action": "ship the webhook retry patch", "due_date": "EOD", "priority": "high", "blocker": null}, {"owner": "Devon Patel", "action": "send the Q1 payroll tax export", "due_date": "Friday", "priority": "medium", "blocker": "waiting on Treasury sign-off"}]}

Example 2 Input:
Meeting Date: 2026-06-15 (Monday)
Participants: Sonia Alvarez, Gideon Park, Nora Kim
Sonia Alvarez: Quick sync on Cedar Library. I merged the login cleanup earlier today.
Gideon Park: Nora, please renew the wildcard SSL cert by June 24 — it blocks the mobile launch.
Nora Kim: On it, I'll renew the SSL certificate by June 24.
Sonia Alvarez: When free, Gideon can archive the legacy catalog search logs — low priority, no rush.
Gideon Park: Works for me, I'll archive the catalog search logs when I have a spare hour.

Example 2 Output:
{"actions": [{"owner": "Nora Kim", "action": "renew the wildcard SSL certificate", "due_date": "June 24", "priority": "high", "blocker": null}, {"owner": "Gideon Park", "action": "archive the legacy catalog search logs", "due_date": null, "priority": "low", "blocker": null}]}
