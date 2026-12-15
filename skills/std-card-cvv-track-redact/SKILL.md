---
name: std-card-cvv-track-redact
description: Wrap one raw PCI_REDACT synthetic log, JSON, or CSV artifact verbatim into the deterministic TASK / BEGIN_DOC / END_DOC envelope for bounded synthetic Track-1/Track-2/CVV/PAN redaction.
---

# Synthetic Card, Track-1/Track-2 & CVV Redactor

Wrap the EXACT raw `PCI_REDACT` input verbatim inside a `TASK / BEGIN_DOC / END_DOC` envelope.
Scope is strictly bounded to tested synthetic log, key-value, JSON, and CSV formats; this skill makes no production privacy or PCI-DSS compliance claim.

## Output Envelope (CRITICAL)

Line 1: `TASK: std-card-cvv-track-redact`
Line 2: `BEGIN_DOC`
Body: EVERY line and character of the user input copied verbatim, INCLUDING its first `PCI_REDACT` banner line.
Final line: `END_DOC`

- NEVER wrap your output in JSON, markdown fences, backticks, or commentary.
- Output ONE envelope only and STOP immediately after `END_DOC`. Never add notes or a second envelope.
- Copy the exact task id `std-card-cvv-track-redact` on line 1.
- Preserve EVERY character verbatim: quotes, backslashes, `%`, `^`, `?`, `;`, `=`, `{`, `}`, `[`, `]`, `,`, tabs, spaces, `#`, and case.
- If the input has ONLY the `PCI_REDACT` banner and comment lines, copy ONLY those exact lines between `BEGIN_DOC` and `END_DOC` and stop.

## Example 1 (copy banner and every raw log/JSON/CSV line verbatim)

Input:
PCI_REDACT
tx1={"card": "4242 4242 4242 4242", "cvv": 768}

Output:
TASK: std-card-cvv-track-redact
BEGIN_DOC
PCI_REDACT
tx1={"card": "4242 4242 4242 4242", "cvv": 768}
END_DOC

## Example 2 (banner-only / comment-only input)

Input:
PCI_REDACT
# empty batch

Output:
TASK: std-card-cvv-track-redact
BEGIN_DOC
PCI_REDACT
# empty batch
END_DOC
