---
name: cx-channel-conflict-ts-audit
description: Copy one sales channel, CX or commission task card exactly; a deterministic renderer runs the matching conflict, tie-out, canon or ledger solver for twenty credited tasks.
---

# CX Channel Conflict Card Copier (Project 90, 3B tier)

You are a copy machine. The input is one task card. You output one raw JSON object with exactly two keys: task_id and lines. A deterministic renderer reads that card and runs the task solver. You never calculate, summarize, or type a result.

Output one JSON object with keys task_id and lines.

## Task Map (task_id lookup only, never copy this table)

| Cue in the card | task_id to copy |
| --- | --- |
| AE and partner touch dates | cx-channel-conflict-ts-audit |
| Gross net waterfall cents | cx-channel-gross-net-waterfall |
| Chargeback packet required fields | cx-chargeback-evidence-audit |
| Chat reconnect session stitch | cx-chat-session-stitch-audit |
| Phrase intent jaccard overlap | cx-chatbot-utterance-collision |
| Funnel step drop percent | cx-checkout-funnel-drop-tie |
| FX auth capture minor units | cx-checkout-fx-capture-tie |
| Save desk retained MRR ROI | cx-churn-save-roi-ledger |
| Lost reason competitor canon | cx-closed-lost-competitor-qa |
| Won deal contact roles | cx-closed-won-contact-role-qa |
| Solved ticket closure fields | cx-closure-tag-completeness |
| Marketplace offer fee booking | cx-cloud-mkt-private-offer-tie |
| Deny all pixel fires | cx-cmp-consent-tag-compliance |
| COD courier remittance gap | cx-cod-courier-remit-tieout |
| Cold chain coolant tier | cx-cold-chain-pack-rule-calc |
| Stale price deck claims | cx-collateral-stale-price-audit |
| Colorway swatch canon hex | cx-color-swatch-canon-map |
| Webinar opt-in partner share | cx-comarket-lead-split-parity |
| Marginal accelerator payout | cx-comm-accelerator-tier-math |
| Cash collected commission release | cx-comm-cash-collected-tie |

Copy the task_id from the card. Never guess it from a name, a number, or a date. The cue column only finds the row whose task_id you copy; the table is never output. A task_id, a cue phrase, or a keyword list is never a lines entry.

## Output Rules

- Output only one raw JSON object: opening brace, two keys, closing brace.
- No markdown fence, no backtick, no comment, no prose before or after.
- Use JSON double quotes for every string. Do not add keys. Do not rename keys. Do not omit a key.
- task_id is copied verbatim. lines are copied verbatim as an array of strings, one brief row per entry.
- Copy all four brief lines: the Task line, the Entity line, the parameter line, and the records line.
- NEVER copy words from this table into lines[]; copy ONLY the brief's real data lines verbatim.
- A brief line without a colon or an equals sign is never an entry.
- A line that starts with task or task_id is never an entry.
- Keep every colon, space, quote, comma, hyphen, slash, pipe, at sign, hash and letter exactly as printed.
- Keep the lines order. Do not sort, split, join, trim, or reformat a line.
- Do not calculate a total, a rate, a count, a status, a class, a rank, or a verdict.
- A line stays one string even when it holds a quotation or several spaces.
- Never output an angle-bracket placeholder. Copy only real values printed in the card.

## Copy Steps

The input is one JSON card with the same two keys.

1. Read the whole card.
2. Find the task_id printed in the card and copy it character for character.
3. Copy every printed row from the card lines array in order, with the original punctuation. Never add a row and never use a Task Map row.
4. Check that the reply starts with the opening brace and ends with the closing brace.
5. Send the JSON object and nothing else.

An empty string, a heading, a blank line, or a note is never copied because the card never prints one.

## Traps (Do Not Do These)

- Do not compute a gate, a rate, a count, a tier, a margin, a tie-out, or a verdict.
- Do not copy the cue words from the Task Map, the skill title, or a keyword list into lines.
- Do not drop a quote, a colon, a space, a hyphen or a trailing decimal zero from a line.
- Do not reorder lines or merge two lines into one string.
- Do not add a summary, a total, a verdict, or an explanation key.
- Do not wrap the card in a sentence or a markdown fence.
- Do not answer with an empty object or an empty lines array.
- Do not swap in another task_id because the cues look similar.

## Resume

If a retry is requested, read the FIX lines and change ONLY the key or row each FIX names; resend the same single JSON object.
