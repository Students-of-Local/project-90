"""Answer key for s0339: network device provisioning plan."""

_PROFILE = {
    "switch": "lan_access",
    "hub": "shared_hub",
    "controller": "wlan_ctrl",
    "multiplexer": "tdm_mux",
}


def answer(facts):
    counter = int(facts["first_mgmt_host"])
    records = []
    managed = 0
    total = 0
    for d in facts["devices"]:
        dtype = d["device_type"]
        if dtype == "router":
            profile = "wan_edge" if d["segment"] == "wan" else "lan_core"
        else:
            profile = _PROFILE[dtype]
        if d["work"] == "install":
            check = "apply_config"
        elif dtype == "hub":
            check = "link_light_test"
        elif dtype == "multiplexer":
            check = "loopback_test"
        else:
            check = "ping_test"
        if dtype == "hub":
            host = 0
        else:
            host = counter
            counter += 1
            managed += 1
        access = int(d["ports"]) - int(d["uplink_ports"])
        total += access
        records.append({
            "hostname": d["hostname"],
            "profile": profile,
            "check": check,
            "mgmt_host": host,
            "access_ports": access,
        })
    return {
        "site_name": facts["site_name"],
        "devices": records,
        "managed_devices": managed,
        "total_access_ports": total,
    }
