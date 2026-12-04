import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0342" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "software_name": "Bastion Edge Firewall",
    "version": "4.2.1",
    "kind": "firewall",
    "min_disk_gb": 20,
    "min_ram_gb": 8,
    "reboot_policy": "windows_only",
    "supported_os": ["windows_server_2022", "ubuntu_22", "rhel_9"],
    "ports": [
        {"port": 443, "protocol": "tcp", "direction": "inbound", "necessity": "required"},
        {"port": 514, "protocol": "udp", "direction": "inbound", "necessity": "optional"},
        {"port": 8883, "protocol": "tcp", "direction": "outbound", "necessity": "required"},
    ],
    "hosts": [
        {"hostname": "HSC-FW-01", "os": "ubuntu_22", "free_disk_gb": 48.5, "ram_gb": 16, "installed_state": "not_installed"},
        {"hostname": "HSC-FW-02", "os": "windows_server_2022", "free_disk_gb": 15, "ram_gb": 16, "installed_state": "older_version"},
        {"hostname": "HSC-FW-03", "os": "macos_14", "free_disk_gb": 100, "ram_gb": 16, "installed_state": "not_installed"},
        {"hostname": "HSC-FW-04", "os": "windows_server_2022", "free_disk_gb": 30, "ram_gb": 8, "installed_state": "older_version"},
    ],
}
TEXT = (
    "Ticket 5521: install Bastion Edge Firewall 4.2.1 for Harbor Supply Co.\n"
    "Ports 443 tcp, 514 udp, 8883 tcp. Hosts HSC-FW-01 HSC-FW-02 HSC-FW-03 HSC-FW-04.\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": TEXT, "expected": EXPECTED}


class T(unittest.TestCase):
    def test_expected_values(self):
        h = EXPECTED["hosts"]
        self.assertEqual(h[0]["steps"], ["export_current_rules", "verify_checksum", "run_installer", "open_firewall_ports", "start_service", "verify_service"])
        self.assertEqual(h[1]["preflight"], "low_disk")
        self.assertEqual(h[2]["preflight"], "unsupported_os")
        self.assertEqual(h[2]["package_type"], "pkg")
        self.assertEqual(h[3]["steps"], ["export_current_rules", "verify_checksum", "remove_old_version", "run_installer", "reboot_host", "open_firewall_ports", "start_service", "verify_service"])
        self.assertEqual([r["rule"] for r in EXPECTED["firewall_rules"]], ["allow_inbound", "leave_closed", "allow_outbound"])
        self.assertEqual((EXPECTED["hosts_ready"], EXPECTED["hosts_blocked"]), (2, 2))

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(TEXT, json.dumps(EXPECTED)), [])

    def _bad(self, mutate):
        o = json.loads(json.dumps(EXPECTED))
        mutate(o)
        return json.dumps(o)

    def test_bad_outputs_fail(self):
        def drop(o): del o["hosts_ready"]
        def sw(o): o["software"] = "x"
        def pre(o): o["hosts"][0]["preflight"] = "low_ram"
        def pkg(o): o["hosts"][0]["package_type"] = "rpm"
        def port_str(o): o["firewall_rules"][0]["port"] = "443"
        def rule(o): o["firewall_rules"][1]["rule"] = "allow_inbound"
        def steps(o): o["hosts"][3]["steps"].remove("reboot_host")
        def cnt(o): o["hosts_ready"] = 3
        def ver(o): o["version"] = "4.2.2"
        def hostname(o): o["hosts"][0]["host"] = "HSC-FW-0"
        def typ(o): o["hosts_blocked"] = True
        for m in (drop, sw, pre, pkg, port_str, rule, steps, cnt, ver, hostname, typ):
            self.assertTrue(check.check_grade(CASE, self._bad(m)), m.__name__)

    def test_format_failures(self):
        good = json.dumps(EXPECTED)
        self.assertTrue(check.check_grade(CASE, ""))
        self.assertTrue(check.check_grade(CASE, good + " junk"))
        self.assertTrue(check.check_grade(CASE, "```json\n" + good + "\n```"))
        self.assertTrue(check.check_grade(CASE, "{}"))

    def test_whole_float_integer_ok(self):
        o = json.loads(json.dumps(EXPECTED))
        o["hosts_ready"] = 2.0
        self.assertEqual(check.check_grade(CASE, json.dumps(o)), [])


if __name__ == "__main__":
    unittest.main()
