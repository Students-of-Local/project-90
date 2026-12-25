---
name: sec-linux-grub-theme-efi
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| efibootmgr -v & /boot/efi tree to orphan boot entry & space audit | `sec-linux-grub-theme-efi` |
| Linux hyprland.conf to monitor syntax & bind collision audit | `sec-linux-hyprland-conf-lint` |
| KDE kglobalshortcutsrc INI to chord conflict & orphan audit | `sec-linux-kde-kglobalshortcut` |
| Desktop/workstation scrub & trim timers to schedule collision | `sec-linux-md-btrfs-scrub-cron` |
| nix-store --gc --print-roots + du dump to safe GC root prune | `sec-linux-nix-store-gc-plan` |
| Arch/Fedora .pacnew/.rpmnew config diffs to security merge plan | `sec-linux-pacman-pacnew-audit` |
| lspci -nn + iommu_groups tree to VFIO passthrough isolation | `sec-linux-pci-iommu-groups` |
| PipeWire & WirePlumber SPA-JSON to quantum & rate lint | `sec-linux-pipewire-wp-conf` |
| /etc/polkit-1/rules.d/*.rules JS to scope & YES-grant audit | `sec-linux-polkit-rules-lint` |
| RPM .spec packaging file to SPDX license & %files lint | `sec-linux-rpm-spec-lint` |
| SELinux ausearch AVC denial log to context & boolean triage | `sec-linux-selinux-avc-triage` |
| lm-sensors sensors -j JSON dump to thermal & fan alarm report | `sec-linux-sensors-thermal-parse` |
| snap connections output to risky interface grant audit | `sec-linux-snap-apparmor-audit` |
| Host RAM GB + hibernate spec to zram-generator & swappiness | `sec-linux-swap-zram-calc` |
| Sway / i3 window manager config to bindsym collision & rule lint | `sec-linux-sway-i3-config-lint` |
| systemd-boot /boot/loader/entries/*.conf to kernel & UUID lint | `sec-linux-systemd-boot-entry` |
| ~/.config/systemd/user/*.service to graphical target & env lint | `sec-linux-systemd-user-units` |
| Linux /etc/tlp.conf to battery charge-threshold & governor lint | `sec-linux-tlp-powertop-audit` |
| Linux /etc/udev/hwdb.d/*.hwdb to modalias & keycode lint | `sec-linux-udev-hwdb-lint` |
| Waybar config.jsonc + style.css to module & ID selector audit | `sec-linux-waybar-jsonc-lint` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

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
