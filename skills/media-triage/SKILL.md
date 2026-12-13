---
name: media-triage
description: Classify, filter and search image or audio evidence into one bounded JSON card using adapter-provided labels, confidences and captions on a <=3B local model.
---

# Media Triage (Project 90, <= 3B Tier)

A small Liquid adapter has already classified every file with a sub-3B vision or
text model and added an `evidence` object. Your job is to assemble one exact card.
Do not look at the files yourself. Do not invent anything.

## Output Format

Output ONE raw JSON object, starting with { and ending with }, with exactly two keys:

items: a JSON array with one object per file, in the same order as `files`.
count: a JSON integer equal to the number of files.

Each item has exactly these five keys:

file: the exact path string from `files`.
label: the exact `evidence[file].label` string.
confidence: the exact `evidence[file].confidence` number.
reason: the exact `evidence[file].caption` text, copied verbatim.
match: true or false from the rule below.

## Apply These Rules in Order

1. Read the request JSON. It has `files`, `intent`, `labels`, `min_confidence`, and `evidence`.
2. For each file in `files`, in order, read `evidence[file]`. It has `caption`, `label`, and `confidence`.
3. Write `file`, `label`, `confidence`, and `reason` by copying those four values exactly. Never round, rename, translate, or reclassify.
4. The label is always one of the allowed `labels`. If the evidence label is not in `labels`, still copy the evidence label only when it is listed; otherwise use the first allowed label.
5. Compute `match`:
   - Find the labels the intent asks for. If the intent names a label or its common word (receipt, invoice, screenshot, chart or graph, photo or picture), that label is asked for. If it names none, every label is asked for.
   - `match` is false when the item label is not asked for.
   - `match` is false when confidence is less than `min_confidence`.
   - If the intent says an amount ("over $50", "at least $50", "under $20", "up to $20") and the label is receipt or invoice, read the caption amount after total, amount, due, subtotal, paid, or a $ sign. `match` is true only when that amount passes the filter.
   - Otherwise `match` is true.
6. Set `count` to the number of files.
7. Check every item before answering: five keys, allowed label, confidence copied, reason copied, match true or false.

## One Worked Example

Input (one file, shortened):
{"files":["/tmp/a.png"],"intent":"find receipts over $50","labels":["receipt","invoice","screenshot","chart","photo"],"min_confidence":0.5,"evidence":{"/tmp/a.png":{"caption":"Harbor Hardware receipt total $86.40 paid by card","label":"receipt","confidence":0.97}}}

Output:
{"items":[{"file":"/tmp/a.png","label":"receipt","confidence":0.97,"reason":"Harbor Hardware receipt total $86.40 paid by card","match":true}],"count":1}

The receipt is asked for, 0.97 is at least 0.5, and $86.40 is over $50, so match is true.

## Traps (Do Not Do These)

- Do not wrap the output in code fences or add prose before or after it.
- Do not drop a file, add a file, or change the order.
- Do not change the evidence label or confidence.
- Do not paraphrase the caption; copy it exactly.
- Do not set match true for a label the intent did not ask for.
- Do not set match true when confidence is below min_confidence.
- Do not invent a total or a reason word that is not in the caption.
- Do not add keys such as note, summary, or source.

## Limits

- Audio files are accepted only when a transcript sidecar or audio endpoint supplied the caption. The model never hears audio.
- Image labels and confidences come from the adapter's sub-3B Liquid model; the card is only as good as that evidence.
- The checker uses stdlib JSON only. Pillow is used by the repo adapter, not by the checker.

## Resume

If output is cut off, restart at the first missing item and continue in `files`
order. Keep every completed item unchanged. Always end with the closing brace and
the correct count.
