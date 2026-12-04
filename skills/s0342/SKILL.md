---
name: s0342
description: Turn a network software install work order into a JSON install plan (install, upgrade, skip, blocked) with security and firewall software staged first.
---

# Network Software Install Plan (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"ticket":"<ticket id>","items":[{"host":"<host>","package":"<package>","action":"<action>","stage":"<stage>"}],"changes":<int>,"blocked":<int>}

- ticket, host, package: copy character for character (keep capital letters, spaces, dashes).
- package: the name only, no version number.
- items: one object per work order row, in the SAME order as the input. Never drop or reorder rows.
- changes: how many rows have action install or upgrade (whole number).
- blocked: how many rows have action blocked (whole number).

## Steps (do them for every row, in order)

1. Read host, package, category, host OS, installer platform, installed version, required version.
2. action (use the FIRST rule that fits):
   - `blocked`: installer platform is not the same as the host OS (Windows build on a Linux host, etc.). The version does not matter.
   - `install`: installed version is the word none.
   - `upgrade`: installed version is LOWER than required version.
   - `skip`: installed version is equal to or HIGHER than required version (nothing to do).
3. Comparing versions: split at the dots and compare number by number, left to right, as whole numbers. 4.10.0 is HIGHER than 4.9.2 (10 is bigger than 9). A missing part counts as 0, so 2.0 equals 2.0.0.
4. stage:
   - `security_first` when category is firewall, antivirus or VPN client.
   - `general_second` for monitoring agent or network utility.
   - stage depends only on category, not on action. A blocked firewall is still security_first.
5. Count changes and blocked, and write the JSON.

## Traps (Do Not Do These)

- Do not sort rows so security comes first; keep the input order. Stage is only a label.
- Do not compare versions as decimals or text (4.10 is not smaller than 4.9).
- Do not write the version into package.
- Do not use any action word other than install, upgrade, skip, blocked.
- Do not add fields, notes or markdown.

## Example

Input:
Change ticket CHG-4471. Deploy to branch hosts.
| Host | Package | Type | Host OS | Installer | Installed | Required |
| fw-edge-02 | Northgate Edge Firewall | firewall | Linux | Linux build | none | 4.10.0 |
| Harbor Supply Co Branch PC | ClearGuard AV | antivirus | Windows | Windows build | 4.9.2 | 4.10.0 |
| mon-01 | NetPulse Agent | monitoring agent | macOS | Windows build | 2.0 | 2.0.0 |
| sw-lab-3 | PortScope | network utility | Linux | Linux build | 1.5.0 | 1.4.9 |

Output:
{"ticket":"CHG-4471","items":[{"host":"fw-edge-02","package":"Northgate Edge Firewall","action":"install","stage":"security_first"},{"host":"Harbor Supply Co Branch PC","package":"ClearGuard AV","action":"upgrade","stage":"security_first"},{"host":"mon-01","package":"NetPulse Agent","action":"blocked","stage":"general_second"},{"host":"sw-lab-3","package":"PortScope","action":"skip","stage":"general_second"}],"changes":2,"blocked":1}

Why: row 1 not installed so install; row 2 4.9.2 is below 4.10.0 so upgrade; row 3 Windows build on macOS so blocked; row 4 1.5.0 is above 1.4.9 so skip.
