---
name: n94-cloud-sec-01
description: Route Linux/macOS desktop security, WireGuard, Wi-Fi, firewall, APFS, Brew, crashlog, DNS, and pf.conf audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N94 Cloud Sec 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Distrobox assemble distrobox.ini to image, mount & export lint | `sec-linux-distrobox-ini-lint` |
| Desktop WireGuard client .conf to DNS leak & MTU 1420 audit | `sec-linux-wireguard-desktop` |
| ~/.config/mimeapps.list to broken .desktop handler audit | `sec-linux-xdg-mimeapps-lint` |
| /etc/X11/xorg.conf.d/*.conf to InputClass & Option type lint | `sec-linux-xorg-libinput-conf` |
| macOS Wi-Fi diagnostics dump to RSSI/SNR/MCS & DFS health card | `sec-macos-airport-wifi-parse` |
| Ghostty / Alacritty terminal config to font, color & bind lint | `sec-macos-alacritty-ghostty` |
| macOS socketfilterfw dump to firewall, stealth & allow audit | `sec-macos-alf-firewall-audit` |
| tmutil listlocalsnapshots + diskutil apfs list to thin plan | `sec-macos-apfs-snapshot-plan` |
| brew info --json=v2 dump to deprecated, disabled & unsigned audit | `sec-macos-brew-cask-quarantine` |
| brew services list JSON to crashed daemon & root-plist audit | `sec-macos-brew-services-audit` |
| macOS .ips JSON crash log to exception & crashed-thread card | `sec-macos-crashreport-parse` |
| macOS diskutil apfs list dump to FileVault & container audit | `sec-macos-diskutil-raid-check` |
| macOS scutil --dns dump to split-DNS & VPN leak audit | `sec-macos-dns-scutil-audit` |
| Archive/repo file listing to .DS_Store & AppleDouble purge plan | `sec-macos-finder-dsstore-clean` |
| brew doctor & config output to Rosetta arch & symlink audit | `sec-macos-homebrew-prefix-diag` |
| karabiner.json complex_modifications to keycode & conflict lint | `sec-macos-karabiner-json-lint` |
| macOS sfltool dumpbtm output to unrecognized login-item report | `sec-macos-login-items-audit` |
| Apple .mobileconfig XML profile to UUID & PayloadType audit | `sec-macos-mdm-mobileconfig` |
| macOS /etc/newsyslog.conf to mode, size KB & interval lint | `sec-macos-newsyslog-conf-lint` |
| macOS /etc/pf.conf & anchors to rule order & lockout lint | `sec-macos-pf-anchor-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
