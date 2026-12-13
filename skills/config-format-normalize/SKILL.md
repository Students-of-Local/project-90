---
name: config-format-normalize
description: Convert a documented YAML, TOML, INI or HCL subset into canonical JSON plus line diagnostics.
---

# Config Format Normalize (Project 90, <= 3B Tier)

Input is one JSON object:

```
{"FORMAT":"yaml|toml|ini|hcl","TEXT":"<raw config>"}
```

Output is ONE JSON object, no fences, no prose:

```
{"config":<object|null>,"diagnostics":[{"line":<int>,"code":"<CODE>","message":"<text>"}]}
```

## Output rules

1. Output only the JSON object. First character `{`, last character `}`.
2. JSON style: double quotes, `true` / `false` / `null`, no trailing commas.
3. Object key order is not compared; sort keys A-Z for readability.
4. `config` is the parsed object, or `null` on a fatal error.
5. Diagnostics are compared as `(line, code)` pairs. `message` is free short text.
6. Line numbers are 1-based physical lines of TEXT; blank and comment lines count.
7. No comments in the output. Comments in TEXT are dropped.

## Diagnostic codes

- `DUP_KEY`: duplicate key, section, or table. Not fatal. The LAST value wins.
- `BAD_INDENT`: YAML indentation is wrong. Fatal.
- `SYNTAX`: a line does not fit the grammar. Fatal.

Fatal rule: on a fatal error output `"config":null` and exactly ONE diagnostic, the FIRST
fatal line with its code. Drop any `DUP_KEY` diagnostics seen before it.

## Scalars (same in all four formats)

Trim the token, then in order:

- `"double quoted"` -> string; unescape `\\` `\"` `\n` `\t`; other `\x` stays `\x`.
- `'single quoted'` -> string; `''` means one `'`.
- `true` / `false` in any case -> JSON boolean.
- `null` / `NULL` / `~` / empty -> JSON null.
- `-?(0|[1-9][0-9]*)` -> integer. `-?digits.digits` -> float. Exponent form -> float.
- Anything else -> string.

Inline lists `[a, b]` -> JSON array of scalars; `[]` -> `[]`.

## YAML subset

- One entry per line: `key: value` or `key:` (block opener).
- Spaces only, exactly 2 per level. Tabs, an odd count, or a jump of more than one level
  is `BAD_INDENT`.
- Indent may increase only after a `key:` line that has no value.
- A list is `key:` followed by `- item` lines at the next level. Items are scalars.
- `key:` with no child block -> null.
- Keys are bare `[A-Za-z0-9_.-]+` (or quoted). Root must be a mapping.
- `#` starts a comment at line start or after a space; inside quotes it is text.
- Duplicate key at one level -> `DUP_KEY` at the later line; the later value wins.

## TOML subset

- `[a.b]` opens a table (nested object). `[[a.b]]` appends a new object to list `a.b`.
- `key = value`. A key may not contain a dot unless the whole key is quoted.
- Values: scalars, inline arrays, one-line inline tables `{ k = v, ... }`.
- `#` comments outside quotes. Indentation is ignored.
- A repeated `[table]` header -> `DUP_KEY`, tables merge. A repeated key in a table ->
  `DUP_KEY`, later value wins. A line with no `=` is `SYNTAX`.

## INI subset

- `[section]` opens a section. Keys before the first section are at root.
- `key = value` or `key: value` (first separator outside quotes).
- `;` or `#` starts a comment at line start or after a space; inside quotes it is text.
- A repeated section -> `DUP_KEY`, merge. A repeated key -> `DUP_KEY`, later wins.
- A line with no separator is `SYNTAX`. An empty value -> null.

## HCL subset (attribute blocks only)

- `key = value` attributes.
- `type "label" ... {` opens a block; a line `}` closes it.
- Canonical nesting: `root[type][label1][label2][...] = body`. Repeated identical blocks
  merge (later keys win).
- Values: scalars, inline arrays, one-line inline objects.
- `#` and `//` comments to end of line; `/* ... */` block comments. Indent is ignored.
- An unclosed brace, a stray `}`, or a line that is neither attribute nor block is `SYNTAX`.

## Procedure

1. Read FORMAT and TEXT.
2. Drop comment lines and blank lines; keep the physical line number of every kept line.
3. Type every scalar with the shared scalar rules.
4. Build nested objects and lists. Apply `DUP_KEY` with last-wins.
5. On the first fatal line, stop: config null, one diagnostic.
6. Write the JSON object and diagnostics in line order.

## Traps

- Do not output YAML/TOML/INI text, fences, or a sentence.
- Do not keep comments, quote marks around quoted keys, or duplicate keys twice.
- Do not merge two different sections into one key.
- Do not turn a number into a string or a string into a number.
- Do not number diagnostics from 0.

## Examples

Example 1
Input: `{"FORMAT":"yaml","TEXT":"db:\n  host: local\n  port: 5432\n"}`
Output: `{"config":{"db":{"host":"local","port":5432}},"diagnostics":[]}`

Example 2
Input: `{"FORMAT":"toml","TEXT":"[srv]\nport = 80\nport = 81\n"}`
Output: `{"config":{"srv":{"port":81}},"diagnostics":[{"line":3,"code":"DUP_KEY","message":"duplicate key port"}]}`

Example 3
Input: `{"FORMAT":"ini","TEXT":"[cache]\nttl = 60\nbroken setting\n"}`
Output: `{"config":null,"diagnostics":[{"line":3,"code":"SYNTAX","message":"no key/value separator"}]}`

## Resume

If the checker rejects your output, reread its FIX line. Fix only that defect: fences or a
missing field, a quoted number or unquoted boolean, a lost nesting level, a missing or extra
diagnostic. Re-emit the whole JSON object.
