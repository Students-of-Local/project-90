---
name: s0339
description: Turn a LAN installation work order (supernet plus VLAN device counts and growth) into an exact VLSM subnet plan as JSON.
---

# LAN Subnet Plan from a Work Order (Project 90, <= 3B Tier)

You read a work order for a new LAN. It names a /24 supernet and lists VLANs, each with a
wired device count and a growth percent. You size each VLAN's subnet, place the subnets
inside the /24, and report the values a technician types into the switch and router.

## Output Format

Reply with ONE JSON object. No markdown fences, no commentary. Keys in this order:

{"vlans":[
{"name":"...","required_addresses":0,"prefix_length":0,"subnet_mask":"...","network_last_octet":0,"gateway_last_octet":0,"broadcast_last_octet":0}
],"addresses_allocated":0}

- One object in "vlans" per VLAN row, in the SAME ORDER as the work order.
- "name" is copied exactly from the work order.
- All numbers are plain integers (no quotes). "subnet_mask" is a string.

## Steps

1. List each VLAN in work-order order: name, devices, growth percent.
2. required_addresses = devices + (devices x growth / 100), rounded UP to a whole number, then + 1
   (the 1 is the gateway address). Growth 0% means no growth.
3. Look up the block in this table (use the first row where required_addresses fits):

| required_addresses | prefix_length | subnet_mask     | block size |
|--------------------|---------------|-----------------|-----------|
| 2 to 2             | 30            | 255.255.255.252 | 4         |
| 3 to 6             | 29            | 255.255.255.248 | 8         |
| 7 to 14            | 28            | 255.255.255.240 | 16        |
| 15 to 30           | 27            | 255.255.255.224 | 32        |
| 31 to 62           | 26            | 255.255.255.192 | 64        |
| 63 to 126          | 25            | 255.255.255.128 | 128       |
| 127 to 254         | 24            | 255.255.255.0   | 256       |

   (Required of 1 does not occur; the minimum is 2.)
4. Place the blocks. Order the VLANs by block size, LARGEST first. If two blocks are the same
   size, the one that is earlier in the work order goes first.
5. Start at offset 0. Each VLAN in that placement order gets network_last_octet = current offset;
   then add its block size to the offset.
6. gateway_last_octet = network_last_octet + 1.
   broadcast_last_octet = network_last_octet + block size - 1.
7. addresses_allocated = the sum of all block sizes (the final offset).
8. Write the JSON with the VLANs back in work-order order.

## Traps (Do Not Do These)

- Do not forget the +1 for the gateway.
- Round growth UP: 12.2 devices needs 13. 12.0 stays 12.
- Do not place in work-order order; place largest block first, but WRITE in work-order order.
- Do not write IP addresses, only the last octet numbers.
- Do not wrap output in ``` fences. Do not add keys.
- Do not change the VLAN name spelling.

## Example

Input:
LAN INSTALLATION WORK ORDER WO-5521
Site: Harbor Street Clinic
Supernet assigned: 10.40.7.0/24
Equipment: 24-port access switch, uplink to core router
VLAN | Name       | Wired devices | Growth allowance
30   | Printers   | 3             | 0%
10   | Office     | 20            | 25%
20   | Voice      | 8             | 50%
99   | Management | 1             | 0%

Working:
- Printers: 3 + 0 = 3, +1 = 4 -> /29, block 8
- Office: 20 + 5 = 25, +1 = 26 -> /27, block 32
- Voice: 8 + 4 = 12, +1 = 13 -> /28, block 16
- Management: 1 + 0 = 1, +1 = 2 -> /30, block 4
- Placement largest first: Office at 0, Voice at 32, Printers at 48, Management at 56
- Total = 32 + 16 + 8 + 4 = 60

Output:
{"vlans":[
{"name":"Printers","required_addresses":4,"prefix_length":29,"subnet_mask":"255.255.255.248","network_last_octet":48,"gateway_last_octet":49,"broadcast_last_octet":55},
{"name":"Office","required_addresses":26,"prefix_length":27,"subnet_mask":"255.255.255.224","network_last_octet":0,"gateway_last_octet":1,"broadcast_last_octet":31},
{"name":"Voice","required_addresses":13,"prefix_length":28,"subnet_mask":"255.255.255.240","network_last_octet":32,"gateway_last_octet":33,"broadcast_last_octet":47},
{"name":"Management","required_addresses":2,"prefix_length":30,"subnet_mask":"255.255.255.252","network_last_octet":56,"gateway_last_octet":57,"broadcast_last_octet":59}
],"addresses_allocated":60}

## Self-check before answering

- Every network_last_octet is a multiple of its block size.
- No two blocks overlap; the largest block starts at 0.
- gateway = network + 1; broadcast = network + block - 1.
- Same number of VLAN objects as rows in the work order.
