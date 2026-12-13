---
name: html-head-audit
description: Extract a raw HTML document's head metadata and image alt strings into a 7-key JSON card that a deterministic script converts into the exact SEO audit JSON on <=3B models.
---

# HTML Head Audit Card (Project 90, <= 3B Tier)

Input is a raw HTML document with a head and a body snippet. Output ONE raw JSON object with
these EXACT 7 keys in this order:

title, description, canonical, h1_count, img_alts, has_viewport, og_title

A deterministic script counts missing alt attributes from `img_alts` and collapses whitespace.
You NEVER count missing alts in your head.

## Output Contract

- Output ONLY one raw JSON object starting with { and ending with }.
- No markdown fences, no prose before or after, no comments, no extra keys.
- Use null when a text value is absent or empty. `h1_count` is a JSON integer (0, 1, 2).
- `has_viewport` is JSON true or false, never "true" or "yes".
- `img_alts` is a JSON array of strings with ONE entry per `<img>` tag in document order.

## Field Rules

Tag names and attribute names are case-insensitive (`<H1>`, `<h1>`, `<Meta NAME="description">`).
Attribute order and single vs double quotes do not change the answer.

1. title: text inside the FIRST `<title>` element. If there is no `<title>` element at all,
   output null, even when og:title is present. Never copy og:title or `<h1>` into title.
2. description: the content value of the first `<meta>` with `name="description"`. Missing or
   empty -> null.
3. canonical: the href value of the `<link>` with `rel="canonical"`. Ignore alternate,
   stylesheet, icon, preload, and hreflang links. Copy the URL verbatim without adding or
   removing a trailing slash. Missing or empty -> null.
4. h1_count: total number of `<h1>` elements in the document (0, 1, 2, ...).
5. img_alts: inspect EVERY `<img>` tag in the document from top to bottom (including inside
   `<div>`, `<figure>`, or `<a>`). For each `<img>` tag:
   - If it has an `alt="..."` attribute with text, push that exact alt string into `img_alts`.
   - If it has NO `alt` attribute, or `alt=""`, or only spaces, push `""` (empty string).
   - If the page has no `<img>` tags at all, output `[]`.
6. has_viewport: true if ANY `<meta>` has `name="viewport"` (regardless of its content),
   otherwise false.
7. og_title: the content value of the first `<meta>` with `property="og:title"`. Missing or
   empty -> null.

## Examples

Example 1 (one image has alt, one image lacks alt):
<!DOCTYPE html>
<html><head>
<title>  Cedar Mill   Bakery  </title>
<meta name="description" content="Sourdough loaves baked daily.">
<link rel="canonical" href="https://cedarmill.example/bread">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta property="og:title" content="Cedar Mill">
</head><body>
<h1>Daily Bread</h1>
<div><img src="loaf.jpg" alt="Fresh sourdough loaf"></div>
<div><img src="oven.jpg"></div>
</body></html>

Output:
{"title": "Cedar Mill Bakery", "description": "Sourdough loaves baked daily.", "canonical": "https://cedarmill.example/bread", "h1_count": 1, "img_alts": ["Fresh sourdough loaf", ""], "has_viewport": true, "og_title": "Cedar Mill"}

Example 2 (no `<title>` tag, every `<img>` inside `<div>` has alt):
<html><head><meta property="og:title" content="Ridge Line Outfitters"></head><body>
<h1>Trail Gear</h1>
<div><img src="pack.jpg" alt="Hiking pack"></div>
<div><img src="boots.jpg" alt="Leather boots"></div>
</body></html>

Output:
{"title": null, "description": null, "canonical": null, "h1_count": 1, "img_alts": ["Hiking pack", "Leather boots"], "has_viewport": false, "og_title": "Ridge Line Outfitters"}

## Resume

If this run restarts or a reply is rejected, re-read the HTML from top to bottom and output
the same 7-key JSON object with one `img_alts` string per `<img>` tag.
