import re

SECURITY = ("firewall", "antivirus", "vpn_client")


def _ver(s):
    return [int(x) for x in re.findall(r"\d+", str(s))]


def _cmp(a, b):
    x, y = _ver(a), _ver(b)
    n = max(len(x), len(y))
    x += [0] * (n - len(x))
    y += [0] * (n - len(y))
    return (x > y) - (x < y)


def _action(it):
    if it["installer_platform"] != it["host_os"]:
        return "blocked"
    if str(it["installed_version"]).strip().lower() == "none":
        return "install"
    if _cmp(it["installed_version"], it["required_version"]) < 0:
        return "upgrade"
    return "skip"


def answer(facts):
    items = []
    for it in facts["items"]:
        items.append({
            "host": it["host"],
            "package": it["package"],
            "action": _action(it),
            "stage": "security_first" if it["category"] in SECURITY else "general_second",
        })
    return {
        "ticket": facts["ticket"],
        "items": items,
        "changes": sum(1 for i in items if i["action"] in ("install", "upgrade")),
        "blocked": sum(1 for i in items if i["action"] == "blocked"),
    }
