---
name: s0339
description: Turn a LAN/WAN installation or test work order into JSON subnet parameters per segment and configuration profile per device.
---

# LAN/WAN Configuration Parameters (Project 90, <= 3B Tier)

Input: a work order with (a) a site address pool `10.X.0.0/16`, (b) a list of segments (name, VLAN number, host count, growth %), (c) a list of equipment (hostname, type, LAN or WAN, total ports, ports in use, work = install or test).

Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"segments":[{"name":"...","vlan_id":0,"prefix_length":0,"usable_hosts":0,"network_octet2":0,"network_octet3":0,"network_octet4":0,"gateway_octet4":0}],"devices":[{"hostname":"...","profile":"...","step":"...","spare_ports":0}]}

One entry per segment and one per device, in the SAME ORDER as the input. Copy names and hostnames character for character (keep capital letters, hyphens, spaces).

## Steps for each segment

1. grown = hosts x (100 + growth) / 100. If not a whole number, round UP (55.2 becomes 56).
2. need = grown + 1 (the +1 is the gateway).
3. block = the smallest size in this table whose usable count is at least need:

| block | usable_hosts | prefix_length |
|---|---|---|
| 4 | 2 | 30 |
| 8 | 6 | 29 |
| 16 | 14 | 28 |
| 32 | 30 | 27 |
| 64 | 62 | 26 |
| 128 | 126 | 25 |
| 256 | 254 | 24 |
| 512 | 510 | 23 |
| 1024 | 1022 | 22 |

4. Place the segments: list them biggest block first (equal blocks keep input order). offset starts at 0. Each segment in that list gets the current offset, then offset = offset + its block.
5. network_octet2 = the pool second octet (42 for 10.42.0.0/16).
6. network_octet3 = offset divided by 256, whole part only. network_octet4 = offset - 256 x network_octet3.
7. gateway_octet4 = network_octet4 + 1.
8. vlan_id = the VLAN number as written.

## Steps for each device

1. spare_ports = ports total - ports in use.
2. profile by type (use the table, exact words):
   - hub -> passive_repeat
   - switch -> vlan_trunk
   - router and the work order says LAN -> inter_vlan_routing
   - router and the work order says WAN -> wan_uplink
   - controller -> controller_adopt
   - multiplexer -> channel_map
   (LAN or WAN only matters for routers.)
3. step: work is install -> apply_config. Work is test -> run_tests.

## Traps (Do Not Do These)

- Do not sort the output; only the placement in step 4 uses the biggest-first order.
- usable_hosts is block - 2, not the block size.
- Round the grown host count UP, never down.
- Do not drop the +1 for the gateway.
- Numbers are plain digits, no quotes. Words only from the lists above.
- If a FIX: line comes back, change only what it says and answer again.

## Example

Input:
LAN/WAN INSTALLATION WORK ORDER - Harbor Supply Co
Address pool: 10.42.0.0/16
Segments (name | VLAN | hosts | growth):
Front Office | 10 | 50 | 10%
Warehouse Scanners | 20 | 120 | 20%
Guest WiFi | 30 | 12 | 25%
Printers | 40 | 5 | 0%
Equipment (hostname | type | scope | ports | in use | work):
SW-2F-01 | switch | LAN | 24 | 18 | install
RTR-EDGE-1 | router | WAN | 8 | 3 | test

Work:
- Front Office: 50 x 110 / 100 = 55, need 56, block 64, usable 62, prefix 26.
- Warehouse Scanners: 144, need 145, block 256, usable 254, prefix 24.
- Guest WiFi: 15, need 16, block 32, usable 30, prefix 27.
- Printers: 5, need 6, block 8, usable 6, prefix 29.
- Biggest first: Warehouse Scanners offset 0; Front Office offset 256 (octet3 1, octet4 0); Guest WiFi offset 320 (octet3 1, octet4 64); Printers offset 352 (octet3 1, octet4 96).
- SW-2F-01: spare 6, vlan_trunk, apply_config. RTR-EDGE-1: spare 5, router on WAN -> wan_uplink, run_tests.

Output:
{"segments":[{"name":"Front Office","vlan_id":10,"prefix_length":26,"usable_hosts":62,"network_octet2":42,"network_octet3":1,"network_octet4":0,"gateway_octet4":1},{"name":"Warehouse Scanners","vlan_id":20,"prefix_length":24,"usable_hosts":254,"network_octet2":42,"network_octet3":0,"network_octet4":0,"gateway_octet4":1},{"name":"Guest WiFi","vlan_id":30,"prefix_length":27,"usable_hosts":30,"network_octet2":42,"network_octet3":1,"network_octet4":64,"gateway_octet4":65},{"name":"Printers","vlan_id":40,"prefix_length":29,"usable_hosts":6,"network_octet2":42,"network_octet3":1,"network_octet4":96,"gateway_octet4":97}],"devices":[{"hostname":"SW-2F-01","profile":"vlan_trunk","step":"apply_config","spare_ports":6},{"hostname":"RTR-EDGE-1","profile":"wan_uplink","step":"run_tests","spare_ports":5}]}
