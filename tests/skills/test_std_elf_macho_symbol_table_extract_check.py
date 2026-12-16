from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-elf-macho-symbol-table-extract"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("_render_std_elf_macho_symbol_table_extract", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("_check_std_elf_macho_symbol_table_extract", SKILL_DIR / "scripts" / "check.py")


class TestStdElfMachoSymbolTableExtract(unittest.TestCase):
    def test_retry_preserves_empty_list_fields_without_echoing_values(self):
        for key, task in CHECK.KEY_TO_TASK.items():
            native = {key: {"private_label": [], "marker": "private_marker"}}
            incorrect = json.dumps({"task_id": task, "status": "valid"})
            ok, msg = CHECK.check_runtime(json.dumps(native), incorrect)
            self.assertFalse(ok)
            self.assertEqual(msg, CHECK.UNIFORM_RUNTIME_FIX)
            self.assertIn("[]", msg)
            self.assertNotIn("private_label", msg)
            self.assertNotIn("private_marker", msg)

    def _iter_cases(self, split: str):
        p = SKILL_DIR / "evals" / f"{split}.jsonl"
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                yield json.loads(line)

    def test_all_eval_cases_pass_render_runtime_and_grade(self) -> None:
        for split in ("dev", "heldout"):
            for case in self._iter_cases(split):
                req = json.dumps({"task_id": case["task_id"], "input": json.loads(case["input"])}, separators=(",", ":"))
                rendered = RENDER.render(req)
                self.assertEqual(json.loads(rendered), case["expected"], f"{split}:{case['id']}")
                ok_rt, msg_rt = CHECK.check_runtime(case["input"], rendered)
                self.assertTrue(ok_rt, f"runtime fail {split}:{case['id']}: {msg_rt}")
                ok_gr, msg_gr = CHECK.check_grade(case, rendered)
                self.assertTrue(ok_gr, f"grade fail {split}:{case['id']}: {msg_gr}")

    def test_mutations_and_wrong_routes_fail_both_phases(self) -> None:
        for case in self._iter_cases("dev"):
            exp = copy.deepcopy(case["expected"])
            bad_tid = copy.deepcopy(exp)
            bad_tid["task_id"] = "std-wrong-task"
            self.assertFalse(CHECK.check_runtime(case["input"], json.dumps(bad_tid))[0])
            self.assertFalse(CHECK.check_grade(case, json.dumps(bad_tid))[0])

            bad_st = copy.deepcopy(exp)
            bad_st["status"] = "invalid" if exp["status"] == "valid" else "valid"
            self.assertFalse(CHECK.check_runtime(case["input"], json.dumps(bad_st))[0])
            self.assertFalse(CHECK.check_grade(case, json.dumps(bad_st))[0])

            if exp["status"] == "valid":
                for field in ("defined_global", "module", "fixed_bytes", "min_clearance_um", "fit_type", "total_count"):
                    if field in exp:
                        mut = copy.deepcopy(exp)
                        v = exp[field]
                        mut[field] = (v + 1) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v) + "X"
                        self.assertFalse(CHECK.check_runtime(case["input"], json.dumps(mut))[0])
                        self.assertFalse(CHECK.check_grade(case, json.dumps(mut))[0])

    def checked(self, tid, payload):
        result = RENDER.compute(tid, payload)
        self.assertTrue(CHECK.check_runtime(json.dumps(payload), json.dumps(result))[0])
        return result

    def test_oid_paths_and_bounds(self):
        def parse(body):
            return self.checked("std-snmp-mib-oid-tree-extract", {"snmp_mib": {
                "mib_text": "SAMPLE DEFINITIONS ::= BEGIN\n" + body + "\nEND"}})

        def chain(end):
            return "\n".join(f"x{i} OBJECT IDENTIFIER ::= {{ x{i+1} 1 }}" for i in range(1100)) + (
                "\nx1100 OBJECT IDENTIFIER ::= { " + end + " 2 }")

        for end, error in (("iso", "OID_TOO_LONG"), ("missing", "UNRESOLVED_PARENT"), ("x0", "OID_CYCLE")):
            self.assertEqual(parse(chain(end))["errors"], [error])
        self.assertEqual(parse("leaf OBJECT IDENTIFIER ::= { itu-t 39 }")["nodes"][0]["oid"], "0.39")
        self.assertEqual(parse("leaf OBJECT IDENTIFIER ::= { itu-t 40 }")["errors"], ["INVALID_SECOND_ARC"])
        self.assertEqual(parse("leaf OBJECT IDENTIFIER ::= { iso 5")["errors"], ["UNPARSEABLE_DECLARATION"])

    def test_braced_origin_and_empty_fit(self):
        tid = "std-elf-macho-symbol-table-extract"
        data = {"binary_format": "elf", "nm_text": "entry T 00000100", "rpaths": ["${ORIGIN}/lib"]}
        self.assertEqual(self.checked(tid, {"bin_sym": data})["rpaths"], data["rpaths"])
        data["rpaths"].append("$ORIGIN/lib")
        self.assertEqual(self.checked(tid, {"bin_sym": data})["errors"], ["DUPLICATE_RPATH"])
        fit = self.checked("std-iso286-shaft-hole-fits", {"iso286": {"nominal_mm": 22, "fit": None}})
        self.assertEqual((fit["status"], fit["errors"]), ("needs_more_data", ["EMPTY_SPEC"]))

    def test_domain_edge_cases_and_invariants(self) -> None:
        # ELF/Mach-O conservation law: defined_global + defined_local + undefined == total_symbols
        r_nm = self.checked("std-elf-macho-symbol-table-extract", {"bin_sym": {
            "binary_format": "elf",
            "nm_text": "a T 1000\nb t 1010\nc U\nd W 1020\ne w\nf V 1030\ng v\n",
            "rpaths": ["$ORIGIN/lib"],
        }})
        self.assertEqual(r_nm["status"], "valid")
        self.assertEqual(r_nm["defined_global"] + r_nm["defined_local"] + r_nm["undefined"], r_nm["total_symbols"])
        self.assertEqual(r_nm["weak"], 4)

        # SNMP MIB: reject duplicate root OID & leading-zero subid
        r_mib = self.checked("std-snmp-mib-oid-tree-extract", {"snmp_mib": {
            "mib_text": "BAD-MIB DEFINITIONS ::= BEGIN\nrootDup OBJECT IDENTIFIER ::= { dod 1 }\nbadSub OBJECT IDENTIFIER ::= { enterprises 01 }\nEND\n",
        }})
        self.assertIn("DUPLICATE_OID", r_mib["errors"])
        self.assertIn("INVALID_SUBID", r_mib["errors"])

        # ISO 286: half-micrometer js6 on odd IT6 (25mm IT6=13 -> +-6.5), exact boundary 6mm in (3,6], 3mm rejected
        r_js = self.checked("std-iso286-shaft-hole-fits", {"iso286": {"nominal_mm": 25, "fit": "H7/js6"}})
        self.assertEqual(r_js["status"], "valid")
        self.assertEqual(r_js["shaft_upper_um"], 6.5)
        self.assertEqual(r_js["shaft_lower_um"], -6.5)
        self.assertEqual(r_js["fit_type"], "transition")

        r_b6 = self.checked("std-iso286-shaft-hole-fits", {"iso286": {"nominal_mm": 6, "fit": "H7/h6"}})
        self.assertEqual(r_b6["status"], "valid")
        self.assertEqual(r_b6["hole_upper_um"], 12)
        self.assertEqual(r_b6["shaft_lower_um"], -8)

        # ISO 3166-2: strict uppercase only, JP-00 and JP-48 rejected; optional authoritative name/type audit
        r_sub = self.checked("std-iso3166-2-subdivision-lint", {"iso3166_2": {"codes": ["JP-00", "JP-48", "us-ca"]}})
        self.assertEqual(r_sub["status"], "invalid")
        self.assertIn("UNKNOWN_SUBDIVISION", r_sub["errors"])
        self.assertIn("INVALID_CODE_FORMAT", r_sub["errors"])

        r_sub_ok = self.checked("std-iso3166-2-subdivision-lint", {"iso3166_2": {
            "codes": ["US-CA", "GB-NIR"],
            "assertions": {"US-CA": {"name": "California", "type": "State"}, "GB-NIR": {"name": "Northern Ireland", "type": "Province"}},
        }})
        self.assertEqual(r_sub_ok["status"], "valid")
        r_sub_bad = self.checked("std-iso3166-2-subdivision-lint", {"iso3166_2": {
            "codes": ["US-CA"],
            "assertions": {"US-CA": {"name": "Texas", "type": "Province"}},
        }})
        self.assertEqual(r_sub_bad["errors"], ["NAME_MISMATCH", "TYPE_MISMATCH"])

    def test_review47_regressions_nm_rpath_snmp_ipfix(self) -> None:
        # Defined symbol without hex value must fail
        r_noval = self.checked("std-elf-macho-symbol-table-extract", {"bin_sym": {
            "binary_format": "elf", "nm_text": "main T\n", "rpaths": [],
        }})
        self.assertIn("MISSING_SYMBOL_ADDR", r_noval["errors"])
        self.assertTrue(CHECK.check_runtime(json.dumps({"bin_sym": {"binary_format": "elf", "nm_text": "main T\n", "rpaths": []}}), json.dumps(r_noval))[0])

        # Normalized absolute RPATH /tmp detection and duplicate normalized aliases
        for bad_rp in ("/opt/../tmp/lib", "/var/./tmp/lib", "///dev/shm/plugins", "/usr/lib/../../tmp"):
            r_rp = self.checked("std-elf-macho-symbol-table-extract", {"bin_sym": {
                "binary_format": "elf", "nm_text": "main T 00001000\n", "rpaths": [bad_rp],
            }})
            self.assertIn("TMP_RPATH", r_rp["errors"], bad_rp)
        r_dup_rp = self.checked("std-elf-macho-symbol-table-extract", {"bin_sym": {
            "binary_format": "elf", "nm_text": "main T 00001000\n", "rpaths": ["/opt/tool/lib", "/opt/tool/./lib"],
        }})
        self.assertIn("DUPLICATE_RPATH", r_dup_rp["errors"])

        # SNMP: 128 arcs allowed, 129 rejected, iso 40 rejected, DESCRIPTION + MODULE-IDENTITY + NOTIFICATION-TYPE supported
        r_128 = self.checked("std-snmp-mib-oid-tree-extract", {"snmp_mib": {
            "mib_text": "M-MIB DEFINITIONS ::= BEGIN\nc OBJECT IDENTIFIER ::= { enterprises" + " 1" * 122 + " }\nEND\n",
        }})
        self.assertEqual(r_128["status"], "valid")
        r_129 = self.checked("std-snmp-mib-oid-tree-extract", {"snmp_mib": {
            "mib_text": "M-MIB DEFINITIONS ::= BEGIN\nc OBJECT IDENTIFIER ::= { enterprises" + " 1" * 123 + " }\nEND\n",
        }})
        self.assertIn("OID_TOO_LONG", r_129["errors"])
        r_iso40 = self.checked("std-snmp-mib-oid-tree-extract", {"snmp_mib": {
            "mib_text": "M-MIB DEFINITIONS ::= BEGIN\nc OBJECT IDENTIFIER ::= { iso 40 }\nEND\n",
        }})
        self.assertIn("INVALID_SECOND_ARC", r_iso40["errors"])
        r_full = self.checked("std-snmp-mib-oid-tree-extract", {"snmp_mib": {
            "mib_text": (
                'MEDIA-MIB DEFINITIONS ::= BEGIN\n'
                'IMPORTS MODULE-IDENTITY, NOTIFICATION-TYPE, enterprises FROM SNMPv2-SMI;\n'
                'media MODULE-IDENTITY LAST-UPDATED "202512010000Z" ORGANIZATION "Media" CONTACT-INFO "Ops" DESCRIPTION "Catalog." ::= { enterprises 8111 }\n'
                'mediaNotices OBJECT IDENTIFIER ::= { media 0 }\n'
                'loaded NOTIFICATION-TYPE STATUS current DESCRIPTION "Catalog loaded." ::= { mediaNotices 1 }\n'
                'readCount OBJECT-TYPE SYNTAX Counter32 MAX-ACCESS read-only STATUS current DESCRIPTION "Total reads." ::= { media 1 }\n'
                'END\n'
            ),
        }})
        self.assertEqual(r_full["status"], "valid")
        self.assertEqual(r_full["node_count"], 4)

        # IPFIX: impossible record length > 65515 rejected, optional PEN supported, var prefix & template wire cap
        r_big = self.checked("std-netflow-ipfix-ie-map", {"ipfix_ie": {
            "template_id": 511, "fields": [{"ie_id": 82, "length": 65534}, {"ie_id": 1, "length": 8}],
        }})
        self.assertIn("RECORD_TOO_LARGE", r_big["errors"])
        r_var_over = self.checked("std-netflow-ipfix-ie-map", {"ipfix_ie": {
            "template_id": 511, "fields": [{"ie_id": 82, "length": 65515}, {"ie_id": 82, "length": 65535}],
        }})
        self.assertIn("RECORD_TOO_LARGE", r_var_over["errors"])
        r_var_ok = self.checked("std-netflow-ipfix-ie-map", {"ipfix_ie": {
            "template_id": 511, "fields": [{"ie_id": 82, "length": 65514}, {"ie_id": 82, "length": 65535, "enterprise_id": 32473}],
        }})
        self.assertEqual(r_var_ok["status"], "valid")
        self.assertEqual(r_var_ok["fixed_bytes"], 65514)
        r_tmpl_over = self.checked("std-netflow-ipfix-ie-map", {"ipfix_ie": {
            "template_id": 500, "fields": [{"ie_id": 4, "length": 1}] * 16378,
        }})
        self.assertIn("TEMPLATE_TOO_LARGE", r_tmpl_over["errors"])
        r_pen = self.checked("std-netflow-ipfix-ie-map", {"ipfix_ie": {
            "template_id": 512, "fields": [{"ie_id": 100, "length": 8, "enterprise_id": 9}],
        }})
        self.assertEqual(r_pen["status"], "valid")
        self.assertEqual(r_pen["fields"][0]["enterprise_id"], 9)

        # SNMP: multiline DESCRIPTION containing -- stays text across newlines
        r_ml = self.checked("std-snmp-mib-oid-tree-extract", {"snmp_mib": {
            "mib_text": 'LOG-MIB DEFINITIONS ::= BEGIN\nlogCount OBJECT-TYPE SYNTAX Counter32 MAX-ACCESS read-only STATUS current DESCRIPTION "Status\n-- OK" ::= { enterprises 8219 }\nEND',
        }})
        self.assertEqual(r_ml["status"], "valid")
        self.assertTrue(CHECK.check_runtime(json.dumps({"snmp_mib": {"mib_text": 'LOG-MIB DEFINITIONS ::= BEGIN\nlogCount OBJECT-TYPE SYNTAX Counter32 MAX-ACCESS read-only STATUS current DESCRIPTION "Status\n-- OK" ::= { enterprises 8219 }\nEND'}}), json.dumps(r_ml))[0])

    def test_adversarial_shapes_and_strict_json(self) -> None:
        for bad in ('{"a":NaN}', '{"a":Infinity}', '{"a":1,"a":2}', ''):
            with self.assertRaises(ValueError):
                RENDER.strict_json_loads(bad)
            with self.assertRaises(ValueError):
                CHECK._loads_strict(bad)

        probes = [
            ("std-elf-macho-symbol-table-extract", {"bin_sym": {"binary_format": {}, "nm_text": "a T 1", "rpaths": [{}]}}),
            ("std-snmp-mib-oid-tree-extract", {"snmp_mib": {"mib_text": 123}}),
            ("std-netflow-ipfix-ie-map", {"ipfix_ie": {"template_id": True, "fields": [{"ie_id": True, "length": 10**400}]}}),
            ("std-iso286-shaft-hole-fits", {"iso286": {"nominal_mm": True, "fit": []}}),
            ("std-iso3166-2-subdivision-lint", {"iso3166_2": {"codes": [{}, 123, None]}}),
        ]
        for tid, payload in probes:
            out = RENDER.render(json.dumps({"task_id": tid, "input": payload}))
            self.assertTrue(CHECK.check_runtime(json.dumps(payload), out)[0], tid)

    def test_cli_entrypoints_and_uniform_runtime_diagnostic(self) -> None:
        case = next(self._iter_cases("dev"))
        with tempfile.TemporaryDirectory() as td:
            req_p, case_p, out_p, bad_p = (Path(td) / n for n in ("req.json", "case.json", "out.json", "bad.json"))
            req_p.write_text(json.dumps({"task_id": case["task_id"], "input": json.loads(case["input"])}), encoding="utf-8")
            case_p.write_text(json.dumps(case), encoding="utf-8")
            r = subprocess.run([sys.executable, str(SKILL_DIR / "scripts/render.py"), "--input", str(req_p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out_p.write_text(r.stdout.strip(), encoding="utf-8")
            c_ok = subprocess.run([sys.executable, str(SKILL_DIR / "scripts/check.py"), "runtime", "--case", str(case_p), "--output", str(out_p)], capture_output=True, text=True)
            self.assertEqual(c_ok.returncode, 0, c_ok.stdout + c_ok.stderr)
            bad_p.write_text('{"task_id":"std-wrong"}', encoding="utf-8")
            c_bad = subprocess.run([sys.executable, str(SKILL_DIR / "scripts/check.py"), "runtime", "--case", str(case_p), "--output", str(bad_p)], capture_output=True, text=True)
            self.assertEqual(c_bad.returncode, 1)
            self.assertEqual(c_bad.stdout.strip(), CHECK.UNIFORM_RUNTIME_FIX)


if __name__ == "__main__":
    unittest.main()
