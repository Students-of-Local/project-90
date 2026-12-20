---
name: sec-macos-pkgbuild-scripts
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| macOS .pkg Distribution XML & installer scripts to safety audit | `sec-macos-pkgbuild-scripts` |
| macOS pmset -g custom & assertions to sleep-blocker triage | `sec-macos-pmset-battery-audit` |
| macOS Seatbelt .sb profile to balanced S-expr & deny audit | `sec-macos-sandbox-sbpl-lint` |
| macOS codesign -dvvv & spctl -a output to notarization report | `sec-macos-spctl-notarize-parse` |
| macOS project directory tree to Spotlight indexing exclusion | `sec-macos-spotlight-exclude` |
| macOS project tree + tmutil isexcluded list to bloat exclude | `sec-macos-time-machine-excl` |
| UTM VM config.plist to RAM cap, VirtioFS & CPU topology lint | `sec-macos-vm-utms-utm-config` |
| macOS skhdrc & yabairc dotfiles to hotkey collision & flag lint | `sec-macos-yabai-skhd-lint` |
| /etc/paths + /etc/paths.d + ~/.zprofile to PATH order fix | `sec-macos-zsh-path-helper` |
| AutoHotkey v2 .ahk script to v1 syntax leftovers & hotkey lint | `sec-win-autohotkey-v2-lint` |
| Windows powercfg /batteryreport XML/HTML to wear & cycle card | `sec-win-batterycfg-report-parse` |
| manage-bde -status & Get-Tpm dump to XTS-AES-256 & TPM2 audit | `sec-win-bitlocker-tpm-audit` |
| Chocolatey packages.config to clean Winget manifest migration | `sec-win-choco-winget-diff` |
| Windows Defender Get-MpPreference JSON to broad-exclusion audit | `sec-win-defender-excl-audit` |
| Windows hosts file & ipconfig /displaydns to conflict audit | `sec-win-hosts-dns-cache-lint` |
| PowerShell $PROFILE script to IEX risk & startup bloat audit | `sec-win-powershell-profile` |
| Windows scoop export JSON to unmaintained bucket & shim audit | `sec-win-scoop-bucket-audit` |
| Windows Registry security export JSON to UAC & SMBv1 audit | `sec-win-smartscreen-uac-audit` |
| Windows Terminal settings.json to GUID & keybinding lint | `sec-win-terminal-json-lint` |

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
