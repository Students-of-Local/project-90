---
name: doc-find
description: Turn a search request over a local text or markdown corpus into a search card of query terms plus fixed synonym expansions; a deterministic tool then returns the best passages with exact file, line, score, and snippet.
---

# Local Corpus Passage Search

Input is exactly one JSON object:

    {"root": "/data/handbook", "query": "renewal notice period", "glob": "*.md", "limit": 5}

- `root`: absolute path of the corpus directory.
- `query`: what the reader is looking for, in plain words.
- `glob`: which files to search, relative to root (`*.md`, `**/*.md`, `contracts/*.md`).
- `limit`: how many passages to return.

You do NOT search the files. You emit a search card and a deterministic tool does the
ranking. Your whole job is one JSON object with the five keys below, copied fields plus the
term list you build in Step 2.

## Step 1 - Copy the four fields

Copy `root`, `query`, `glob`, and `limit` character for character from the input. Never
retype a path, never change the limit.

## Step 2 - Build `query_terms`

1. Lowercase the query. Split it into words on anything that is not a letter or digit.
2. Drop every word of length 1 and every word in this stopword list:

       a an and are as at be been but by for from had has have i if in into is it its
       me my not of on or our so than that the their them then there these they this
       to up us was we were what when where which who will with you your

   What is left, in the order it appears, is the content-word list.
3. Write the content words first, in that order.
4. Then walk the content words again from the start. If a word is a key in the table
   below, append that row's words in the printed order. Skip a word that is already in
   the list. Do not add any other word, and do not add a row whose key is not present.

| key | append |
|-----|--------|
| renewal | extension, extend |
| cancel | terminate, termination |
| cancellation | terminate, termination |
| notice | notification, inform |
| window | period, days |
| payment | invoice, remit |
| confidential | proprietary |

Example: query `cancellation window`

    content words: cancellation, window
    cancellation -> terminate, termination
    window       -> period, days
    query_terms: ["cancellation","window","terminate","termination","period","days"]

Example: query `Renewal, NOTICE!`

    content words: renewal, notice
    renewal -> extension, extend
    notice  -> notification, inform
    query_terms: ["renewal","notice","extension","extend","notification","inform"]

## Step 3 - Output the card

Print ONE JSON object and nothing else. No prose, no fences, no `hits` key, no score.

    {"root":"/data/handbook","query":"renewal notice period","glob":"*.md","limit":5,"query_terms":["renewal","notice","period","extension","extend","notification","inform"]}

Rules:

- Exactly five keys: `root`, `query`, `glob`, `limit`, `query_terms`.
- `limit` stays a JSON number; `query_terms` is a flat array of lowercase single words.
- `query_terms` is never empty. If the query has no content words left, use its longest
  original word instead.
- Never invent passages, files, line numbers, or scores. The tool computes all of those.

## Resume

If the tool rejects the card, read each `FIX:` line and change only what it names: a bad
`root` or `glob` gets copied again from the input, a `limit` is restored, and missing
`query_terms` are rebuilt with Step 2. Then print the corrected card, same five keys, no
other text.
