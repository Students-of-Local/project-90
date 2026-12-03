from __future__ import annotations


def answer(facts):
    hosts = []
    for h in facts["hosts"]:
        hosts.append({"host_name": h["host_name"], "install_status": h["install_status"]})
    return {
        "package_name": facts["package_name"],
        "package_version": facts["package_version"],
        "firewall_policy": facts["firewall_policy"],
        "allowed_ports": facts["allowed_ports"],
        "install_window": facts["install_window"],
        "hosts": hosts,
    }
