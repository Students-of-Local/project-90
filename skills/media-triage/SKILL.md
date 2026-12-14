---
name: media-triage
description: Assemble adapter evidence for image or audio files into one bounded JSON card (items and count) with a copied label, confidence, caption reason, and an intent/confidence/amount match flag on a <=3B local model.
---

# Media Triage Card (<= 3B tier)

You receive ONE request JSON with five keys: files, intent, labels, min_confidence, evidence.
An adapter with a sub-3B model already classified every file, so evidence[file] holds caption,
label and confidence. Your job is to copy that evidence into one exact card, in order. Never
open the media, never reclassify a file, never invent a word, number or total.

## Output shape

Output ONLY one raw JSON object with exactly two keys: items and count. No code fence, no
prose, no text before { or after }.

items holds one object per entry of files, in the same order. Each item has exactly five keys:
file, label, confidence, reason, match. count is a JSON integer equal to the number of entries
in files.

Shape to follow, values replaced by the evidence:
{"items":[{"file":"PATH","label":"LABEL","confidence":0.97,"reason":"CAPTION","match":true}],"count":1}

## Copy four values exactly

- file: the exact path string from files, one item per file, same order, none added or dropped.
- label: evidence[file].label character for character; it is always one of labels.
- confidence: evidence[file].confidence as the same JSON number: 0.7 stays 0.7, 0.98 stays
  0.98. Never round it, never swap in a probability, never change it.
- reason: evidence[file].caption, the whole caption verbatim, same words and punctuation.

## match: three tests, all must pass

match is true only when test 1, test 2 and test 3 all pass. Any failing test makes it false.

Test 1, the intent asks for the item label. Lowercase the intent and search it for the words
below as whole words. A label is asked for when any of its words appears in the intent:

- receipt: receipt, receipts, sales slip, store bill, till slip
- invoice: invoice, invoices, bill for payment, amount due
- screenshot: screenshot, screenshots, screen capture, screen grab, screen shot
- chart: chart, charts, graph, graphs, plot, plots
- photo: photo, photos, photograph, photographs, picture, pictures

When the intent names no label at all, every allowed label is asked for. "find photos" asks
only for photo. "find charts and photos" asks for chart and photo. A label the intent did not
name fails this test even when its confidence is high.

Test 2, confidence is high enough: pass when evidence confidence is at least min_confidence.
An equal number passes; a lower number fails.

Test 3, amount filter. It applies only when the item label is receipt or invoice.
Read an amount phrase from the intent: over N, above N, more than N, greater than N, at least N,
under N, below N, less than N, or up to N. With no such phrase, test 3 passes.
With a phrase, read the amount from the caption: the number written after total, amount, due,
subtotal or paid (within a few words of that word), else the first number carrying a $ sign.
Compare exactly as the phrase says; "over" and "under" are strict:

- over, above, more than, greater than: pass only when amount > N; an equal amount fails
- at least: pass when amount >= N
- under, below, less than: pass only when amount < N; an equal amount fails
- up to: pass when amount <= N

A receipt or invoice caption with no readable amount fails test 3 when such a phrase exists.
Every other label ignores test 3.

## Worked example

Request: files ["/tmp/a.png","/tmp/b.png"], intent "find receipts over $50", labels
["receipt","invoice","screenshot","chart","photo"], min_confidence 0.5; evidence "/tmp/a.png"
caption "Harbor Hardware receipt total $86.40 paid by card", label receipt, confidence 0.98;
"/tmp/b.png" caption "Corner Cafe receipt total $12.10 paid by card", label receipt,
confidence 0.97.

Output:
{"items":[{"file":"/tmp/a.png","label":"receipt","confidence":0.98,"reason":"Harbor Hardware receipt total $86.40 paid by card","match":true},{"file":"/tmp/b.png","label":"receipt","confidence":0.97,"reason":"Corner Cafe receipt total $12.10 paid by card","match":false}],"count":2}

Why: a.png passes all three tests: receipt is asked for, 0.98 >= 0.5, and $86.40 > $50. b.png
fails test 3 alone because $12.10 > $50 is false; its label, confidence and reason still copy.

## Traps

- Never add keys such as note, summary, source or probabilities.
- Never reorder, merge, split or drop files; count always equals the number of files.
- Never set match true for a label the intent skipped, and never inflate a confidence.
- Never paraphrase or trim a caption, and never append a reason word of your own.
- Never wrap the card in a code fence and never write sentences around it.
- An audio file is judged only from its transcript caption, like any other caption.

## Limits

Labels and confidences come from the adapter's sub-3B model, so the card is only as good as
that evidence. The checker reads only the request and your card, never the media files.

## Resume

If output is cut off, restart at the first missing item, keep completed items unchanged, and
end with the closing brace and the correct count.
