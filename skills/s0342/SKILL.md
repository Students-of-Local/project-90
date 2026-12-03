---
name: s0342
description: Install network software, including security or firewall software. Summarize package, firewall policy, and per-host install status from a request record.
---

# Install Network Software (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys: package_name, package_version, firewall_policy, allowed_ports, install_window, hosts. No markdown fences, no prose.

## Steps

1. Copy package_name and package_version exactly as written, keeping original capitalization.
2. Set firewall_policy by its exact rule: default_deny if the text says default deny or deny by default; default_allow if it says default allow or allow by default; none otherwise.
3. allowed_ports is the count of listed inbound allowed ports (an integer).
4. install_window: maintenance if a maintenance window is named; business_hours if business hours or working hours; anytime if any time or anytime; otherwise anytime.
5. For each host in request order, copy host_name exactly. install_status: installed if marked installed or done; failed if marked failed or error; pending otherwise (including scheduled).
6. Check every field before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names (copy `Sentinel Shield` as written).
- Do not write a number with commas; write integers plainly.
- Do not invent hosts or ports not in the input.

## Examples

### Example 1
Input: Package Sentinel Shield version 4.2.1. Default deny firewall, 3 allowed ports. Install in the maintenance window. Hosts: edge-01 installed; edge-02 scheduled.
Output: {"package_name":"Sentinel Shield","package_version":"4.2.1","firewall_policy":"default_deny","allowed_ports":3,"install_window":"maintenance","hosts":[{"host_name":"edge-01","install_status":"installed"},{"host_name":"edge-02","install_status":"pending"}]}
