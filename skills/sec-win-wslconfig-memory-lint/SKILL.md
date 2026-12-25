---
name: sec-win-wslconfig-memory-lint
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Windows .wslconfig & /etc/wsl.conf to RAM cap & systemd lint | `sec-win-wslconfig-memory-lint` |
| Browser extension MV3 manifest.json list to permission audit | `sec-xplat-browser-ext-manifest` |
| chezmoi dotfiles repo & .tmpl files to template var & OS lint | `sec-xplat-chezmoi-tmpl-lint` |
| dmidecode -t memory dump to DIMM slot, speed & upgrade plan | `sec-xplat-desktop-ram-upgrade` |
| parted / fdisk / diskutil partition table to 1MiB align check | `sec-xplat-disk-partition-align` |
| Monitor edid-decode / xrandr dump to bandwidth & Hz check | `sec-xplat-display-edid-parse` |
| Espanso text-expander match YAML to duplicate trigger lint | `sec-xplat-espanso-yaml-lint` |
| User & system font file listing to duplicate family/weight map | `sec-xplat-font-duplicate-audit` |
| ~/.gitconfig & includeIf files to GPG signing & URL lint | `sec-xplat-git-config-audit` |
| Multiple blocklist & allowlist files to clean hosts file merge | `sec-xplat-local-hosts-adblock` |
| Neovim lazy-lock.json + plugin specs to SHA & orphan audit | `sec-xplat-neovim-lazy-lock` |
| Obsidian community-plugins.json & manifests to sync & bloat | `sec-xplat-obsidian-plugin-audit` |
| Home-dir snapshot tree + critical dotfile checklist to verify | `sec-xplat-os-backup-verify` |
| NVMe Data Units Written & warranty TBW spec to endurance % | `sec-xplat-raid-smart-tbw-calc` |
| Raycast / Alfred script command headers to schema & arg lint | `sec-xplat-raycast-alfred-json` |
| GNU Stow package tree + target home listing to collision plan | `sec-xplat-stow-symlink-audit` |
| Thunderbird msgFilterRules.dat to RFC 5228 Sieve script | `sec-xplat-thunderbird-sieve` |
| lsusb -v / ioreg USB hub tree to bus mA & USB2 bottleneck | `sec-xplat-usb-lsusb-power-plan` |
| VS Code extensions list + settings.json to bloat & telemetry | `sec-xplat-vscode-ext-bloat` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
