"""Answer key for s0342: build the install runbook for a network/security/firewall software rollout."""
from __future__ import annotations

PACKAGE = {
    "windows_11": "msi",
    "windows_server_2022": "msi",
    "ubuntu_22": "deb",
    "rhel_9": "rpm",
    "macos_14": "pkg",
}


def answer(facts):
    rules = []
    for p in facts["ports"]:
        if p["necessity"] == "optional":
            rule = "leave_closed"
        elif p["direction"] == "inbound":
            rule = "allow_inbound"
        else:
            rule = "allow_outbound"
        rules.append({"port": int(p["port"]), "protocol": p["protocol"], "rule": rule})
    any_allow = any(r["rule"] != "leave_closed" for r in rules)

    hosts = []
    ready = 0
    for h in facts["hosts"]:
        os_name = h["os"]
        if os_name not in facts["supported_os"]:
            pre = "unsupported_os"
        elif h["free_disk_gb"] < facts["min_disk_gb"]:
            pre = "low_disk"
        elif h["ram_gb"] < facts["min_ram_gb"]:
            pre = "low_ram"
        else:
            pre = "ready"
        if pre == "ready":
            ready += 1
            steps = []
            if facts["kind"] == "firewall":
                steps.append("export_current_rules")
            steps.append("verify_checksum")
            if h["installed_state"] == "older_version":
                steps.append("remove_old_version")
            steps.append("run_installer")
            if facts["reboot_policy"] == "windows_only" and os_name.startswith("windows"):
                steps.append("reboot_host")
            if any_allow:
                steps.append("open_firewall_ports")
            steps.append("start_service")
            steps.append("verify_service")
        else:
            steps = ["hold_and_escalate"]
        hosts.append({
            "host": h["hostname"],
            "package_type": PACKAGE[os_name],
            "preflight": pre,
            "steps": steps,
        })
    return {
        "software": facts["software_name"],
        "version": facts["version"],
        "firewall_rules": rules,
        "hosts": hosts,
        "hosts_ready": ready,
        "hosts_blocked": len(hosts) - ready,
    }
