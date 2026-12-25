---
name: academic-grammar-mechanics-lint
description: Route unstructured editorial memos to 1 of 8 academic grammar, mechanics, style, and readability workflows and extract exact typed fields into JSON.
---

# Academic Grammar & Mechanics Memo Router

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT perform the grammar lint, fix typos, or compute readability math yourself. An audited deterministic script computes and verifies the final result from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Manuscript grammar audit for repeated words, phonetic articles, and academic confusables | `acad-gram-article-agreement` |
| Style-manual punctuation check for Oxford comma, US/UK quotes, comma splices, and delimiters | `acad-gram-punctuation-style` |
| Academic number-spelling audit across APA 7, Chicago 18, MLA 9, and IEEE 2023 rules | `acad-gram-number-rules` |
| Heading title-case and sentence-case formatter pinned to academic style manuals | `acad-gram-heading-case` |
| Manuscript acronym registry for undefined, redundant, and underused abbreviations | `acad-gram-acronym-audit` |
| Academic prose audit for passive-voice spans and wordy phrase reductions | `acad-gram-passive-wordiness` |
| Subject-verb agreement audit for quantifiers, existentials, data, and Latin plurals | `acad-gram-sv-agreement` |
| Deterministic manuscript readability and lexical diversity scorecard | `acad-gram-readability-metrics` |

## Extraction Rules

1. Match the memo's opening `Subject:`, `Ticket:`, `Memo -`, `Work Request:`, or `Example Intake:` title line to the exact `workflow` slug above.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`, keeping exact key names and JSON types:
   - NEVER copy example keys or sample text from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER split prose inside a single bullet into extra keys. If the memo has 2 bullets, `"fields"` has ONLY those 2 keys.
   - Unquoted prose text (including deliberate grammar errors, repeated words like `The the`, wrong articles like `a hour`, straight ASCII `"quotes"` escaped as `\"` (note a sentence ending in a quoted word MUST end with `\""` in JSON), apostrophes `'`, double spaces `  `, doubled marks like `..` or `,,`, colons, `||` separators, unclosed `[` or `(`, and unfamiliar codes like `legacy-x`) becomes ONE single JSON string verbatim. Copy the exact ending character: NEVER drop a doubled `..` or closing `\"`, NEVER add an extra `.` or trailing space before the closing `"`, NEVER convert straight `"` to curly quotes, and NEVER fix typos, spelling, spacing, numbers, or punctuation.
   - Unquoted JSON arrays (`["a", "b"]`) and objects (`{"k": 1}`) are valid JSON values: emit them directly as arrays/objects (never wrap them in quotes).
   - Unquoted integers (`20`, `42`) and decimals are bare JSON numbers, and unquoted `true`/`false`/`null` are bare JSON booleans or `null`, even when the bullet key name suggests text or prose.
   - Already-quoted strings (including empty `""`, whitespace-only `"   "`, and padded `" hi "`) are already JSON string literals: copy them with ONE single pair of quotes (`" hi "`), NEVER double-quoted (`"\" hi \""`).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output minified JSON only, with no prose or markdown fences.

## Examples (format only, never copy these sample keys or text into real outputs)

Input:
Example Intake: Sample Blank & Typo Intake
Reference parameters:
- blank_line: "   "
- empty_line: ""
- pad_line: " hi "
- draft_line: The the box held a hour glass and it's lid.

Output:
{"workflow":"<matching-workflow-slug>","fields":{"blank_line":"   ","empty_line":"","pad_line":" hi ","draft_line":"The the box held a hour glass and it's lid."}}

Input:
Memo - Sample Typed Non-String Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x", "y"]
- num_text: 42
- dec_text: 3.14

Output:
{"workflow":"<matching-workflow-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14}}

Input:
Ticket: Sample Quote & Delimiter Intake
Incoming editorial details below:
- flag_kind: legacy-uk
- body_line: Mark "a", "b," and "c."  End "d."

Output:
{"workflow":"<matching-workflow-slug>","fields":{"flag_kind":"legacy-uk","body_line":"Mark \"a\", \"b,\" and \"c.\"  End \"d.\""}}

Input:
Work Request: Sample Missing Details Intake
Submitted values for verification:
(no details provided)

Output:
{"workflow":"<matching-workflow-slug>","fields":null}
