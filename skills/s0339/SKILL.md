---
name: s0339
description: Turn a network work order (LAN/WAN segments with routers, switches, hubs, controllers, multiplexers) into a JSON parameter sheet for installation or testing.
---

# Network Segment Parameter Sheet (Project 90, <= 3B Tier)

You read a work order and define the parameters for configuring (installation) or testing
(testing) each LAN/WAN segment. Answer with ONE JSON object. No ``` fences, no extra words.

## Output Format

{"site": "<site name>", "purpose": "installation", "segments": [
{"segment_name": "<name>", "device_type": "switch", "link_scope": "LAN", "vlan_id": 10,
"prefix_length": 27, "subnet_mask_last_octet": 224, "usable_hosts": 30, "spare_hosts": 10,
"step": "create_vlan_and_assign_ports"}
]}

One object in "segments" per segment row, in the same order as the order. All numbers are
plain integers (no quotes). Use exactly these 9 keys in each segment object.

## Steps

1. Copy the site / customer name character for character (keep capitals, e.g. Harbor Supply Co).
2. purpose: "installation" if the job is to install / configure new equipment.
   "testing" if the job is to test / verify / acceptance-test. Nothing else is allowed.
3. For each segment row copy: segment_name (exact text), device_type, link_scope, vlan_id.
   - device_type is one of: router, switch, hub, controller, multiplexer (write "mux" as multiplexer).
   - link_scope is LAN or WAN (capital letters).
4. hosts needed = the number of hosts/devices to address on that row. Ignore other numbers
   (rack numbers, port speeds, cable lengths, VLAN id).
5. Look up hosts needed in the SUBNET TABLE, copy prefix_length, subnet_mask_last_octet, usable_hosts.
6. spare_hosts = usable_hosts - hosts needed.
7. step: look up purpose + device_type in the STEP TABLE.
8. Check: same number of segment objects as rows; every key present; spare_hosts is not negative.

## SUBNET TABLE (hosts needed -> prefix, mask last octet, usable)

| hosts needed | prefix_length | subnet_mask_last_octet | usable_hosts |
|---|---|---|---|
| 1 to 2 | 30 | 252 | 2 |
| 3 to 6 | 29 | 248 | 6 |
| 7 to 14 | 28 | 240 | 14 |
| 15 to 30 | 27 | 224 | 30 |
| 31 to 62 | 26 | 192 | 62 |
| 63 to 126 | 25 | 128 | 126 |
| 127 to 254 | 24 | 0 | 254 |

Note: for /24 the last mask octet is 0 (mask 255.255.255.0), not 255.
The table already adds the network and broadcast addresses. A row of exactly 30 hosts is /27;
31 hosts is /26. Pick the row where the hosts needed number falls.

## STEP TABLE (the value of "step")

| device_type | purpose = installation | purpose = testing |
|---|---|---|
| router | set_interface_ip_and_routes | ping_and_traceroute |
| switch | create_vlan_and_assign_ports | check_port_link_and_vlan |
| hub | connect_cables_and_power | check_link_lights |
| controller | set_management_ip_and_uplink | check_management_reachability |
| multiplexer | map_channels_and_clock | run_channel_loopback |

The step depends only on purpose and device_type (a WAN router gets the same step as a LAN router).

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not change the spelling or capitalization of site or segment names.
- Do not use the VLAN id, port count or rack number as hosts needed.
- Do not write numbers as strings (write 30, not "30").
- Do not invent IP addresses or extra keys.
- Do not mix up purpose: "install" jobs use the installation column even if they mention a final test.
  Use the main job type named on the order.

## Example 1

Input:
NETWORK WORK ORDER WO-4471
Customer: Harbor Supply Co
Job type: new installation of equipment
Segment | Equipment | Scope | Hosts needed | VLAN
Front Office | switch | LAN | 20 | 10
Warehouse Floor | switch | LAN | 45 | 20
Branch Link | router | WAN | 2 | 30

Output:
{"site": "Harbor Supply Co", "purpose": "installation", "segments": [
{"segment_name": "Front Office", "device_type": "switch", "link_scope": "LAN", "vlan_id": 10, "prefix_length": 27, "subnet_mask_last_octet": 224, "usable_hosts": 30, "spare_hosts": 10, "step": "create_vlan_and_assign_ports"},
{"segment_name": "Warehouse Floor", "device_type": "switch", "link_scope": "LAN", "vlan_id": 20, "prefix_length": 26, "subnet_mask_last_octet": 192, "usable_hosts": 62, "spare_hosts": 17, "step": "create_vlan_and_assign_ports"},
{"segment_name": "Branch Link", "device_type": "router", "link_scope": "WAN", "vlan_id": 30, "prefix_length": 30, "subnet_mask_last_octet": 252, "usable_hosts": 2, "spare_hosts": 0, "step": "set_interface_ip_and_routes"}
]}

## Example 2

Input:
Site: Pine Ridge Clinic - acceptance testing after cabling
Name | Device | Network | Hosts | VLAN | Notes
Dock Cameras | controller | LAN | 130 | 40 | rack 2
Phone Trunk | MUX | WAN | 5 | 50 | leased circuit
Lab Bench | hub | LAN | 6 | 60 | 10 Mbps

Output:
{"site": "Pine Ridge Clinic", "purpose": "testing", "segments": [
{"segment_name": "Dock Cameras", "device_type": "controller", "link_scope": "LAN", "vlan_id": 40, "prefix_length": 24, "subnet_mask_last_octet": 0, "usable_hosts": 254, "spare_hosts": 124, "step": "check_management_reachability"},
{"segment_name": "Phone Trunk", "device_type": "multiplexer", "link_scope": "WAN", "vlan_id": 50, "prefix_length": 29, "subnet_mask_last_octet": 248, "usable_hosts": 6, "spare_hosts": 1, "step": "run_channel_loopback"},
{"segment_name": "Lab Bench", "device_type": "hub", "link_scope": "LAN", "vlan_id": 60, "prefix_length": 29, "subnet_mask_last_octet": 248, "usable_hosts": 6, "spare_hosts": 0, "step": "check_link_lights"}
]}
