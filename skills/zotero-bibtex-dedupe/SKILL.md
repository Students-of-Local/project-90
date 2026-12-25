---
name: zotero-bibtex-dedupe
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Start your reply with `{` and end with `}`. Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| /proc/mdstat & mdadm --detail dump to degraded-array report | `sec-mdadm-raid-health-parse` |
| corosync.conf & pcs config to quorum & STONITH fencing audit | `sec-pacemaker-corosync-audit` |
| /etc/security/limits.d/*.conf to soft <= hard ulimit audit | `sec-pam-limits-conf-lint` |
| pgBackRest /etc/pgbackrest.conf to cipher & retention audit | `sec-pgbackrest-stanza-lint` |
| Container runtime spec to valid Podman Quadlet .container INI | `sec-podman-quadlet-unit` |
| SaltStack top.sls + pillar YAML to template & ref audit | `sec-saltstack-pillar-lint` |
| Samba /etc/samba/smb.conf to SMB3 & guest-disable audit | `sec-samba-smbconf-audit` |
| WezTerm wezterm.lua config to keybind & multiplexer lint | `sec-xplat-wezterm-lua-lint` |
| VS Code/Neovim/WM keybindings JSON to chord-collision audit | `shortcuts-keybind-conflict` |
| smartctl -j NVMe/SATA JSON dump to drive-failure risk scorecard | `smartctl-disk-health` |
| Local worktree paths & .git/info/exclude to untracked artifact leak scan | `sw-git-worktree-gitignore-check` |
| git worktree list --porcelain dump to prunable & branch-lock report | `sw-git-worktree-lock-audit` |
| Repo tracked-file tree + .gitignore to shadowed & dead-glob report | `sw-gitignore-dead-rule-prune` |
| Linux /etc/sysctl.d config to duplicate-key & safe-range audit | `sysctl-tuning-lint` |
| USB VID/PID & permission spec to valid Linux /etc/udev/rules.d file | `udev-rules-gen` |
| Windows recurring job spec to valid Task Scheduler 1.2 XML | `win-task-scheduler-xml` |
| Ranking/rolling-window question to verified SQL window query | `window-func-sql-gen` |
| Windows winget export JSON to minimal reproducible package manifest | `winget-export-clean` |
| Linux app metadata to valid FreeDesktop .desktop entry file | `xdg-desktop-entry-gen` |
| BibTeX/Zotero library to deduplicated AuthorYear citation keys | `zotero-bibtex-dedupe` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings (including `""`, `"   "`, `" hi "`, `"true"`, `"false"`, `"null"`, `"07"`, `"a,1;b,2"`, long hex/repeated strings, colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes and exact character count.
     - NEVER unquote `"true"` to `true`, `"false"` to `false`, `"null"` to `null`, or `"07"` to `7`.
     - NEVER split a quoted `;` or `|` string (`"a,1;b,2"`) into a JSON array.
     - NEVER add a second pair of escaped quotes (double-quoting), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER shorten long repeated/hex strings.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Quoted & Delimited Check
Please review and process the following request details:
- pad_line: " hi "
- flag_str: "true"
- code: "07"
- rows_str: "a,1;b,2"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","flag_str":"true","code":"07","rows_str":"a,1;b,2","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
