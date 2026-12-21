---
name: apt-pin-preferences-gen
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Debian/Ubuntu repo pinning rules to valid /etc/apt/preferences.d file | `apt-pin-preferences-gen` |
| Installed brew formulae/casks to categorized, comment-annotated Brewfile | `brewfile-bundle-audit` |
| Linux serif/sans/mono font fallback list to valid fonts.conf XML | `fontconfig-alias-xml` |
| blkid/lsblk output + mount spec to UUID-safe /etc/fstab lines | `fstab-entry-validate` |
| Messy /etc/hosts file to deduplicated, RFC-1123-valid hosts file | `hosts-file-dedupe-lint` |
| system_profiler/upower battery report to cycle & wear-pct JSON | `laptop-battery-health` |
| macOS dotfiles defaults-write script to domain/type/value lint | `macos-defaults-audit` |
| lpoptions/CUPS printer queue dump to default duplex/paper/IPP audit | `printer-cups-ppd-audit` |
| Linux AppArmor profile to syntax, abstraction & glob audit | `sec-linux-apparmor-profile` |
| Kernel ACPI & thermal dmesg dump to throttle & BIOS error card | `sec-linux-backlight-acpi-log` |
| BlueZ /etc/bluetooth/main.conf to privacy & mode lint | `sec-linux-bluetooth-mainconf` |
| coredumpctl list --json dump to recurring crash & size card | `sec-linux-coredumpctl-triage` |
| /etc/crypttab + cryptsetup luksDump to UUID & Argon2id audit | `sec-linux-crypttab-luks-lint` |
| CUPS /etc/cups/cupsd.conf to localhost & admin ACL audit | `sec-linux-cups-printers-conf` |
| Debian debian/control & copyright to DEP-5 & policy lint | `sec-linux-debian-control-lint` |
| Desktop NIC ethtool settings to Wake-on-LAN & offload audit | `sec-linux-ethtool-wol-audit` |
| Wayland/X11 session env to Fcitx5/IBus IME conflict audit | `sec-linux-fcitx-ibus-env` |
| flatpak info --show-permissions dump to sandbox permission audit | `sec-linux-flatpak-perm-audit` |
| fwupdmgr get-updates --json to critical firmware & ESP audit | `sec-linux-fwupd-uefi-audit` |
| GNOME dconf dump before/after to clean reproducible settings | `sec-linux-gnome-dconf-diff` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
