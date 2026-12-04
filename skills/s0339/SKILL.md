---
name: s0339
description: Read a network equipment work order (routers, switches, hubs, controllers, multiplexers on a LAN or WAN) and output a JSON plan with profile, test step, management host number and usable ports per device.
---

# Network Device Provisioning Plan (Project 90, <= 3B Tier)

The input is a work order: a table, a bullet list, or sentences. It lists devices to
install or test on a LAN or WAN. You output ONE JSON object. No prose, no ``` fences.

## Output Format

{"site_name":"...","devices":[{"hostname":"...","profile":"...","check":"...","mgmt_host":0,"access_ports":0}],"managed_devices":0,"total_access_ports":0}

One object in `devices` per device row, in the same order as the input.
Numbers are plain JSON numbers (no quotes). Keys are exactly those shown.

## Steps

1. site_name: copy the site/customer name exactly (keep capital letters, e.g. `Harbor Supply Co`).
   Leave out labels such as `Site:` or `Customer:` and leave out order numbers.
2. first_mgmt_host: the work order says where management addresses start,
   e.g. `start at 10.20.5.21`, `from .21`, `host 21`. Take only the LAST number: 21.
3. For every device row read six things:
   - hostname: copy character for character (`SW-ACC-02`, `rtr-edge-01`, `Core-R1`). Do not change case.
   - type: router / switch / hub / controller / multiplexer.
     Words: `edge router`,`gateway router` = router. `access switch`,`L3 switch` = switch.
     `repeater hub` = hub. `wireless controller`,`WLAN controller` = controller. `mux` = multiplexer.
   - network: `LAN` (also campus, inside network) or `WAN` (also carrier circuit, ISP handoff).
   - work: `Install` (also installation, deploy) or `Test` (also acceptance test, verify).
   - ports: the TOTAL port count of the device.
   - uplink: how many of those ports are uplink/trunk ports (none written = 0).
4. profile (use this table, nothing else):
   - router and network WAN -> wan_edge
   - router and network LAN -> lan_core
   - switch (LAN or WAN) -> lan_access
   - hub -> shared_hub
   - controller -> wlan_ctrl
   - multiplexer -> tdm_mux
   Only routers look at the network. Every other type ignores it.
5. check:
   - work is Install -> apply_config (for every type).
   - work is Test and type is router, switch or controller -> ping_test
   - work is Test and type is multiplexer -> loopback_test
   - work is Test and type is hub -> link_light_test
6. mgmt_host: go down the devices in order with a counter that starts at first_mgmt_host.
   - Hub: mgmt_host = 0 and the counter does NOT move (a hub is unmanaged).
   - Every other device: mgmt_host = counter, then counter = counter + 1.
   Install or Test makes no difference here.
7. access_ports = ports - uplink (for every device, hubs too).
8. managed_devices = number of devices whose mgmt_host is not 0 (all non-hubs).
9. total_access_ports = add up all access_ports.
10. Before answering, re-read: same device count as the input, same order, hostnames copied exactly.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any words outside the JSON.
- Do not skip a hub: it still gets a record (mgmt_host 0, access_ports = ports - uplink).
- A hub does not use up an address number. The next device takes the same number the hub would have had.
- The word `WAN` or `LAN` changes the profile only for a router. A switch on a WAN is still lan_access.
- `Test` never gives apply_config. `Install` never gives a test step.
- ports is the total, not the access count. Subtract uplink yourself.
- Do not sort, merge or drop rows. Do not invent devices that are not in the input.
- Never put numbers in quotes. Never change a hostname's case.
- Extra lines in the order (notes, contact, dates, order number) are not devices. Ignore them.

## Example 1 (table)

Input:
WORK ORDER 5521 - Harbor Supply Co - Branch rollout
Management addresses: start at 10.20.5.21 and go up one per managed device, in the order listed.
Hostname | Equipment | Network | Work | Ports | Uplink
rtr-edge-01 | edge router | WAN | Install | 4 | 1
SW-ACC-02 | access switch | LAN | Test | 26 | 2
HUB-03 | repeater hub | LAN | Install | 8 | 0
mux-04 | multiplexer | WAN | Test | 16 | 2

Work:
- rtr-edge-01: router on WAN -> wan_edge; Install -> apply_config; counter 21 -> mgmt 21; 4-1 = 3.
- SW-ACC-02: switch -> lan_access; Test -> ping_test; mgmt 22; 26-2 = 24.
- HUB-03: hub -> shared_hub; Install -> apply_config; mgmt 0 (counter stays 23); 8-0 = 8.
- mux-04: multiplexer -> tdm_mux; Test -> loopback_test; mgmt 23; 16-2 = 14.
- managed_devices = 3. total_access_ports = 3+24+8+14 = 49.

Output:
{"site_name":"Harbor Supply Co","devices":[{"hostname":"rtr-edge-01","profile":"wan_edge","check":"apply_config","mgmt_host":21,"access_ports":3},{"hostname":"SW-ACC-02","profile":"lan_access","check":"ping_test","mgmt_host":22,"access_ports":24},{"hostname":"HUB-03","profile":"shared_hub","check":"apply_config","mgmt_host":0,"access_ports":8},{"hostname":"mux-04","profile":"tdm_mux","check":"loopback_test","mgmt_host":23,"access_ports":14}],"managed_devices":3,"total_access_ports":49}

## Example 2 (sentences)

Input:
Site: Quillon Depot. Hand out management hosts from .40 upward.
1. Core-R1 is a LAN router with 8 ports, 2 of them uplinks, to be tested.
2. WLC-7 is a wireless controller on the campus network, 4 ports, 1 uplink, install it.

Work:
- Core-R1: router on LAN -> lan_core; Test -> ping_test; mgmt 40; 8-2 = 6.
- WLC-7: controller -> wlan_ctrl; Install -> apply_config; mgmt 41; 4-1 = 3.
- managed_devices = 2. total_access_ports = 9.

Output:
{"site_name":"Quillon Depot","devices":[{"hostname":"Core-R1","profile":"lan_core","check":"ping_test","mgmt_host":40,"access_ports":6},{"hostname":"WLC-7","profile":"wlan_ctrl","check":"apply_config","mgmt_host":41,"access_ports":3}],"managed_devices":2,"total_access_ports":9}

## If the checker prints FIX: lines

Change only what the line says, then print the whole JSON object again.
