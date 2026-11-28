"""Clairvoyance Artisan Cards (200 roles / 600 outcomes) baseline runner, O*NET 31.0 lexical mapper, and report generator.

Pure Python stdlib (zero external dependencies).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import re
import subprocess
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from p90._clairvoyance_audit import (
    BASELINE_MATCH_AUDIT,
    BASELINE_REVISION_PROVENANCE,
    PRIOR_AUDIT_COMMIT,
    PRIOR_NO_LLM_COUNT,
    RETRIAGED_FROM_NEEDS_LARGER_MODEL,
    RETRIAGED_SMALL_TO_UNMEASURED_SCRIPTABLE,
    VAL_SEED_COUNTERS,
    VAL_SEED_PREFIX,
)
from p90._clairvoyance_data_a import OUTCOME_SPECS_A
from p90._clairvoyance_data_b import OUTCOME_SPECS_B

ALLOWED_CARD_KEYS = frozenset({"num", "name", "fit", "domain", "risk", "outcomes"})
VALID_CLASSES = (
    "no_llm_needed",
    "small_model_skill_or_tool",
    "needs_larger_model",
    "not_checkable",
)
# Tie-breaking order for modal class: more demanding class wins
CLASS_DEMAND_RANK = {
    "not_checkable": 4,
    "needs_larger_model": 3,
    "small_model_skill_or_tool": 2,
    "no_llm_needed": 1,
}
VALID_CLASS_BASES = frozenset({"measured_baseline", "rubric_triage"})
VALID_BASELINE_MATCHES = frozenset({"direct", "pattern_proxy"})
VALID_NOT_CHECKABLE_REASONS = frozenset(
    {
        "subjective_quality",
        "judgment_or_relationship",
        "physical_action",
        "no_ground_truth",
        "requires_private_data",
    }
)
VALID_STANDARD_BASES = frozenset({"published_standard", "constraint_based", "reference_based"})

ONET_31_URL = "https://www.onetcenter.org/dl_files/database/db_31_0_text.zip"
ONET_31_SHA256 = "6883548adf5fde64cf6f801b35d15519c9225f2732c3cab0e281c652d16b23a9"
ONET_JACCARD_THRESHOLD = 0.60
STANDARDS_FAMILIES_BRANCH = "p90/standards-families-2026-11-28"
STANDARDS_FAMILIES_COMMIT = "736c0587a312a4786a6bc070af8a1348b7976f63"

# All 31 published standard URLs verified HTTP 200 on 2026-11-28
VERIFIED_STANDARDS: dict[str, str] = {
    "RFC 5545 (iCalendar)": "https://www.rfc-editor.org/rfc/rfc5545",
    "RFC 4180 (CSV)": "https://www.rfc-editor.org/rfc/rfc4180",
    "RFC 3339 (Timestamps)": "https://www.rfc-editor.org/rfc/rfc3339",
    "RFC 5322 (Internet Message Format)": "https://www.rfc-editor.org/rfc/rfc5322",
    "RFC 8259 (JSON)": "https://www.rfc-editor.org/rfc/rfc8259",
    "RFC 5646 (BCP 47 Language Tags)": "https://www.rfc-editor.org/rfc/rfc5646",
    "RFC 6902 (JSON Patch)": "https://www.rfc-editor.org/rfc/rfc6902",
    "RFC 9562 (UUID)": "https://www.rfc-editor.org/rfc/rfc9562",
    "RFC 5952 (IPv6 Canonical Text)": "https://www.rfc-editor.org/rfc/rfc5952",
    "RFC 4632 (CIDR)": "https://www.rfc-editor.org/rfc/rfc4632",
    "JSON Schema 2020-12": "https://json-schema.org/draft/2020-12/schema",
    "OpenAPI 3.1.1": "https://spec.openapis.org/oas/v3.1.1.html",
    "SemVer 2.0.0": "https://semver.org/spec/v2.0.0.html",
    "Conventional Commits 1.0.0": "https://www.conventionalcommits.org/en/v1.0.0/",
    "W3C WCAG 2.2": "https://www.w3.org/TR/WCAG22/",
    "W3C WebVTT": "https://www.w3.org/TR/webvtt1/",
    "W3C PROV-DM": "https://www.w3.org/TR/prov-dm/",
    "HL7 FHIR R4": "https://hl7.org/fhir/R4/",
    "OASIS UBL 2.1": "https://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1.html",
    "OASIS STIX 2.1": "https://docs.oasis-open.org/cti/stix/v2.1/stix-v2.1.html",
    "Dublin Core DCMI Terms": "https://www.dublincore.org/specifications/dublin-core/dcmi-terms/",
    "SPDX 2.3 Specification": "https://spdx.github.io/spdx-spec/v2.3/",
    "DOL FLSA Overtime (29 CFR Part 778)": "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-V/subchapter-B/part-778",
    "CMS ICD-10": "https://www.cms.gov/medicare/coding-billing/icd-10-codes",
    "CMS NPI Standard": "https://www.cms.gov/regulations-and-guidance/administrative-simplification/nationalprovidentstand",
    "FDA NDC Directory": "https://www.fda.gov/drugs/drug-approvals-and-databases/national-drug-code-directory",
    "NIST SP 800-53 Rev. 5": "https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final",
    "NIST AI RMF 1.0": "https://www.nist.gov/itl/ai-risk-management-framework",
    "USITC HTSUS": "https://hts.usitc.gov/",
    "Schema.org Product": "https://schema.org/Product",
    "ISO 8601 (W3C Date and Time Formats)": "https://www.w3.org/TR/NOTE-datetime",
}

RUBRIC_HEADER: dict[str, str] = {
    "not_checkable": (
        "No objective acceptance test exists for the output (subjective quality, trust/relationship/judgment, "
        "physical action, future forecast with no ground truth, or live private data we cannot define)."
    ),
    "no_llm_needed": (
        "Assigned ONLY when baseline_match == 'direct' (the frozen stdlib script's generator and checker implement "
        "the same input-to-output transformation on the same kind of domain object as candidate_task) AND the script "
        "passed with n >= 30 and 0 failures on BOTH the development seed and a second seed from the same synthetic "
        "generator (class_basis = 'measured_baseline'). Pattern-proxy baselines and unmeasured scriptable candidates "
        "are NEVER assigned no_llm_needed. Covers only the structured-input candidate_task, not unstructured parsing."
    ),
    "small_model_skill_or_tool": (
        "Checkable, bounded-size input not backed by a direct passing baseline here. Holds two distinct slices under "
        "class_basis = 'rubric_triage' (no model was run): (1) non-scriptable messy-text extraction, closed-set "
        "classification, constrained drafting, or tool-assisted lookup (scriptable_candidate_unmeasured = false), and "
        "(2) structured-input deterministic or classic-algorithm candidates (filter, lookup, arithmetic, templating, "
        "bounded search, greedy/DP/exact/ILP/routing solvers on bounded size) without a direct passing baseline "
        "(scriptable_candidate_unmeasured = true; includes all pattern_proxy rows with proxy_baseline preserved)."
    ),
    "needs_larger_model": (
        "Reserved strictly for checkable outcomes where NO deterministic or classic-algorithm solver is plausible AND "
        "the task requires broad domain/world knowledge, open-ended code/IaC/SQL/legal generation, or long-context "
        "multi-document synthesis. Bounded combinatorial/optimization tasks with structured inputs are NOT "
        "needs_larger_model. class_basis = 'rubric_triage' (explicit hypothesis; no larger-model run performed)."
    ),
}

UNMEASURED_SCRIPTABLE_PAIRS = frozenset(
    {
        (9, 1),
        (26, 2),
        (60, 3),
        (73, 3),
        (74, 1),
        (95, 2),
        (151, 1),
        (165, 1),
    }
)

_STOP_WORDS = frozenset({"and", "or", "of", "the", "a", "an", "for", "in", "to", "all", "other", "general"})


def clairvoyance_dir(root: Path) -> Path:
    return root / "docs" / "critiques" / "clairvoyance"


def validation_seed_for(baseline_id: str) -> tuple[str, int]:
    """Derive a deterministic second-seed string (with recorded counter when needed) and integer seed."""
    counter = VAL_SEED_COUNTERS.get(baseline_id, 0)
    source = f"{VAL_SEED_PREFIX}:{baseline_id}" if counter == 0 else f"{VAL_SEED_PREFIX}:{baseline_id}:{counter}"
    seed = int(hashlib.sha256(source.encode("utf-8")).hexdigest()[:8], 16)
    return source, seed


def _normalize_title(text: str) -> str:
    s = text.lower().replace("&", " and ").replace("/", " ").replace("-", " ").replace("–", " ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return " ".join(s.split())


def _tokenize_title(text: str) -> set[str]:
    toks: set[str] = set()
    for t in _normalize_title(text).split():
        if t in _STOP_WORDS:
            continue
        if len(t) > 3 and t.endswith("ies"):
            t = t[:-3] + "y"
        elif len(t) > 3 and t.endswith("es") and not t.endswith(("ses", "xes", "zes")):
            t = t[:-1]
        elif len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        toks.add(t)
    return toks


def _extract_parenthetical_variants(raw_title: str) -> list[str]:
    """Return full title plus outer/inner parenthetical variants (e.g. 'SEO Specialist' from 'X (SEO Specialist)')."""
    variants = [raw_title]
    for inner in re.findall(r"\(([^)]+)\)", raw_title):
        variants.append(inner)
    outer = re.sub(r"\([^)]*\)", " ", raw_title).strip()
    if outer and outer != raw_title:
        variants.append(outer)
    return variants


def load_p90_standards_families_readonly(root: Path) -> dict[str, dict[str, Any]]:
    """Read registry/families.json read-only from branch p90/standards-families-2026-11-28 if present."""
    for ref in (
        f"origin/{STANDARDS_FAMILIES_BRANCH}:registry/families.json",
        f"{STANDARDS_FAMILIES_BRANCH}:registry/families.json",
    ):
        try:
            raw = subprocess.check_output(["git", "show", ref], cwd=root, text=True, stderr=subprocess.DEVNULL)
            data = json.loads(raw)
            return {f["id"]: f for f in data.get("families", [])}
        except (subprocess.CalledProcessError, json.JSONDecodeError, FileNotFoundError):
            continue
    return {}


def _execute_seed(mod: Any, seed: int, n: int) -> tuple[int, int, int, list[str], set[str]]:
    instances = mod.generate_instances(seed=seed, n=n)
    if len(instances) != n:
        raise ValueError(f"{mod.BASELINE_ID}: generate_instances(seed={seed}) returned {len(instances)} != {n}")
    input_hashes = {
        hashlib.sha256(json.dumps(inst["input"], sort_keys=True).encode("utf-8")).hexdigest()
        for inst in instances
    }
    failures = 0
    fail_notes: list[str] = []
    for inst in instances:
        out = mod.solve(inst["input"])
        passed, reason = mod.check(inst["input"], out, inst["expected"])
        if not passed:
            failures += 1
            if len(fail_notes) < 5:
                fail_notes.append(f"{inst['id']}: {reason}")
    return len(instances), len(input_hashes), failures, fail_notes, input_hashes


def run_all_baselines(root: Path) -> dict[str, dict[str, Any]]:
    """Execute every frozen stdlib baseline script on both development and fresh validation seeds."""
    bdir = clairvoyance_dir(root) / "baselines"
    results: dict[str, dict[str, Any]] = {}
    for path in sorted(bdir.glob("*.py")):
        if path.name.startswith("_"):
            continue
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        spec = importlib.util.spec_from_file_location(f"p90_baseline_{path.stem}", path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not import baseline script: {path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        bid = str(mod.BASELINE_ID)
        dev_seed = int(mod.SEED)
        n = int(mod.N_INSTANCES)
        val_seed_source, val_seed = validation_seed_for(bid)

        dev_n, dev_distinct_n, dev_failures, dev_fail_notes, dev_hashes = _execute_seed(mod, dev_seed, n)
        if dev_distinct_n < dev_n:
            raise ValueError(f"{bid}: dev instances are not all distinct ({dev_distinct_n}/{dev_n})")
        val_n, val_distinct_n, val_failures, val_fail_notes, val_hashes = _execute_seed(mod, val_seed, n)
        dev_val_overlap = len(dev_hashes & val_hashes)

        prov = BASELINE_REVISION_PROVENANCE.get(
            bid,
            {"script_revised_after_failure": "unknown", "revision_note": "Provenance not recorded."},
        )
        rel_path = path.relative_to(root).as_posix()
        results[bid] = {
            "baseline_id": bid,
            "script_path": rel_path,
            "sha256": sha,
            "dev_n": dev_n,
            "dev_distinct_n": dev_distinct_n,
            "dev_failures": dev_failures,
            "dev_seed": dev_seed,
            "dev_failure_samples": dev_fail_notes,
            "val_n": val_n,
            "val_distinct_n": val_distinct_n,
            "val_failures": val_failures,
            "val_seed": val_seed,
            "val_seed_source": val_seed_source,
            "val_failure_samples": val_fail_notes,
            "dev_val_overlap": dev_val_overlap,
            "script_revised_after_failure": prov["script_revised_after_failure"],
            "revision_note": str(prov["revision_note"]),
            "checker": str(mod.CHECKER_DESC),
            "p90_family_id": getattr(mod, "P90_FAMILY_ID", None),
        }
    return results


def _baseline_ref_dict(b: dict[str, Any]) -> dict[str, Any]:
    return {
        "baseline_id": b["baseline_id"],
        "script_path": b["script_path"],
        "sha256": b["sha256"],
        "dev_n": b["dev_n"],
        "dev_failures": b["dev_failures"],
        "dev_seed": b["dev_seed"],
        "val_n": b["val_n"],
        "val_distinct_n": b["val_distinct_n"],
        "val_failures": b["val_failures"],
        "val_seed": b["val_seed"],
        "val_seed_source": b["val_seed_source"],
        "script_revised_after_failure": b["script_revised_after_failure"],
        "checker": b["checker"],
    }


def map_cards_to_onet(
    cards: list[dict[str, Any]],
    taxonomy_tsv_path: Path,
    onet_zip_path: Path,
    families_by_id: dict[str, dict[str, Any]],
) -> dict[int, dict[str, Any]]:
    """Perform transparent lexical mapping from 200 card names to O*NET 31.0 occupations, DWAs, and P90 families."""
    tax_by_kind: dict[str, dict[str, str]] = {}
    with taxonomy_tsv_path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            tax_by_kind[row["kind_id"].strip()] = {
                "kind_id": row["kind_id"].strip(),
                "checker_plausible": row["checker_plausible"].strip(),
                "frame_status": row["frame_status"].strip(),
            }

    # Build IWA prefix -> P90 family IDs index
    iwa_to_families: dict[str, set[str]] = defaultdict(set)
    for fid, fam in families_by_id.items():
        for o in fam.get("onet", []):
            oid = str(o.get("id", "")).strip()
            if oid:
                iwa_to_families[oid].add(fid)

    with zipfile.ZipFile(onet_zip_path) as zf:
        occ_titles: dict[str, str] = {}
        with zf.open("db_31_0_text/Occupation Data.txt") as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t"):
                occ_titles[r["O*NET-SOC Code"]] = r["Title"]

        reported_rows: list[tuple[str, str, str]] = []
        for fn, col in (
            ("db_31_0_text/Sample of Reported Titles.txt", "Reported Job Title"),
            ("db_31_0_text/Job Titles.txt", "Job Title"),
        ):
            with zf.open(fn) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t"):
                    reported_rows.append((r["O*NET-SOC Code"], r[col], fn.split("/")[-1]))

        soc_to_dwas: dict[str, list[str]] = defaultdict(list)
        with zf.open("db_31_0_text/Tasks to DWAs.txt") as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t"):
                dwa = r["DWA Element ID"].strip()
                if dwa not in soc_to_dwas[r["O*NET-SOC Code"]]:
                    soc_to_dwas[r["O*NET-SOC Code"]].append(dwa)

    exact_primary: dict[str, list[tuple[str, str]]] = defaultdict(list)
    exact_primary_tok: dict[frozenset[str], list[tuple[str, str]]] = defaultdict(list)
    for soc, title in sorted(occ_titles.items()):
        exact_primary[_normalize_title(title)].append((soc, title))
        tk = frozenset(_tokenize_title(title))
        if tk:
            exact_primary_tok[tk].append((soc, title))

    exact_reported: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    reported_token_index: list[tuple[frozenset[str], str, str, str]] = []
    seen_rep_pair: set[tuple[str, str]] = set()
    for soc, raw_title, _src in reported_rows:
        for var in _extract_parenthetical_variants(raw_title):
            nv = _normalize_title(var)
            if not nv:
                continue
            key = (soc, nv)
            if key in seen_rep_pair:
                continue
            seen_rep_pair.add(key)
            exact_reported[nv].append((soc, occ_titles.get(soc, var), var))
            tv = frozenset(_tokenize_title(var))
            if tv:
                reported_token_index.append((tv, soc, occ_titles.get(soc, var), var))

    mappings: dict[int, dict[str, Any]] = {}
    for card in cards:
        cnum = int(card["num"])
        cname = card["name"]
        cn = _normalize_title(cname)
        ct = frozenset(_tokenize_title(cname))

        matched_socs: list[tuple[str, str]] = []
        method = "unmatched"
        score = 0.0
        matched_alias: str | None = None

        if cn in exact_primary:
            matched_socs = exact_primary[cn][:2]
            method = "exact_normalized_primary"
            score = 1.0
        elif ct in exact_primary_tok:
            matched_socs = exact_primary_tok[ct][:2]
            method = "exact_token_set_primary"
            score = 1.0
        elif cn in exact_reported:
            seen_s = set()
            for soc, otitle, alias in exact_reported[cn]:
                if soc not in seen_s:
                    seen_s.add(soc)
                    matched_socs.append((soc, otitle))
                    if matched_alias is None:
                        matched_alias = alias
                if len(matched_socs) >= 2:
                    break
            method = "exact_normalized_reported_title"
            score = 1.0
        else:
            best_score = 0.0
            best_hit: tuple[str, str, str, str | None] | None = None
            for soc, title in sorted(occ_titles.items()):
                tt = frozenset(_tokenize_title(title))
                if not tt or not ct:
                    continue
                sc = len(ct & tt) / len(ct | tt)
                if sc > best_score:
                    best_score = sc
                    best_hit = (soc, title, "token_jaccard_primary", None)
            for tv, soc, otitle, alias in reported_token_index:
                if not ct:
                    continue
                sc = len(ct & tv) / len(ct | tv)
                if sc > best_score:
                    best_score = sc
                    best_hit = (soc, otitle, "token_jaccard_reported_title", alias)
            if best_hit is not None and best_score >= ONET_JACCARD_THRESHOLD:
                soc, otitle, meth, alias = best_hit
                matched_socs = [(soc, otitle)]
                method = meth
                score = round(best_score, 4)
                matched_alias = alias

        dwas_union: list[str] = []
        for soc, _ot in matched_socs:
            for d in soc_to_dwas.get(soc, []):
                if d not in dwas_union:
                    dwas_union.append(d)

        plaus_rank = {"Y": 0, "W": 1, "N": 2, "": 3}
        matched_kinds_all = [tax_by_kind[d] for d in dwas_union if d in tax_by_kind]
        matched_kinds_all.sort(key=lambda x: (plaus_rank.get(x["checker_plausible"], 9), x["kind_id"]))
        top_kinds = matched_kinds_all[:5]

        matched_fams: set[str] = set()
        for d in dwas_union:
            for iwa, fids in iwa_to_families.items():
                if d == iwa or d.startswith(iwa + "."):
                    matched_fams.update(fids)

        mappings[cnum] = {
            "card_num": cnum,
            "card_name": cname,
            "matched": bool(matched_socs),
            "match_status": "matched" if matched_socs else "unmatched",
            "match_method": method,
            "match_score": score,
            "matched_alias": matched_alias,
            "onet_occupations": [{"soc_code": s, "title": t} for s, t in matched_socs],
            "total_onet_dwas": len(dwas_union),
            "total_taxonomy_matches": len(matched_kinds_all),
            "taxonomy_kinds_top5": top_kinds,
            "matched_p90_families": sorted(matched_fams),
        }

    return mappings


def build_outcomes_classified(root: Path, onet_zip_path: Path = Path("/tmp/onet-31.0/db_31_0_text.zip")) -> dict[str, Any]:
    """Run all frozen baselines on dev+val seeds, perform O*NET 31.0 mapping, and build outcomes-classified.json."""
    cdir = clairvoyance_dir(root)
    cards = json.loads((cdir / "cards.json").read_text(encoding="utf-8"))
    cards_by_num = {int(c["num"]): c for c in cards}

    baselines = run_all_baselines(root)
    families_by_id = load_p90_standards_families_readonly(root)
    onet_mappings = map_cards_to_onet(cards, cdir / "taxonomy-kinds.tsv", onet_zip_path, families_by_id)

    all_specs = list(OUTCOME_SPECS_A) + list(OUTCOME_SPECS_B)
    if len(all_specs) != 600:
        raise ValueError(f"Expected 600 outcome specs, got {len(all_specs)}")

    outcomes_rows: list[dict[str, Any]] = []
    seen_pairs: set[tuple[int, int]] = set()
    baseline_cited_pairs: set[tuple[int, int]] = set()

    for spec in all_specs:
        (
            card_num,
            outcome_idx,
            candidate_task,
            checkable,
            checker_sketch,
            std_key,
            std_basis,
            not_checkable_reason,
            triage,
            baseline_id,
            p90_family_id,
            notes,
        ) = spec
        pair = (int(card_num), int(outcome_idx))
        if pair in seen_pairs:
            raise ValueError(f"Duplicate outcome spec for {pair}")
        seen_pairs.add(pair)

        card = cards_by_num[card_num]
        outcome_text = card["outcomes"][outcome_idx - 1]
        is_unmeasured_scriptable = pair in UNMEASURED_SCRIPTABLE_PAIRS

        std_obj = None
        if std_key is not None:
            if std_key not in VERIFIED_STANDARDS:
                raise ValueError(f"Unverified standard key {std_key!r} at {pair}")
            std_obj = {
                "name": std_key,
                "url": VERIFIED_STANDARDS[std_key],
                "verified_http_status": 200,
                "verified_date": "2026-11-28",
            }
            eff_std_basis = "published_standard"
        else:
            eff_std_basis = std_basis if checkable else None

        p90_fam_ref = None
        if p90_family_id and p90_family_id in families_by_id:
            fam = families_by_id[p90_family_id]
            co = (fam.get("baselines") or {}).get("code_only") or {}
            p90_fam_ref = {
                "family_id": p90_family_id,
                "code_solvable": fam.get("code_solvable"),
                "recorded_solver": co.get("solver"),
                "recorded_solver_sha256": co.get("solver_sha256"),
                "recorded_public": co.get("public"),
                "recorded_sealed": co.get("sealed"),
                "verified_by_rerun": False,
                "source_branch": STANDARDS_FAMILIES_BRANCH,
                "source_commit": STANDARDS_FAMILIES_COMMIT,
            }

        baseline_rec = None
        proxy_baseline_rec = None
        baseline_match: str | None = None
        baseline_match_reason: str | None = None
        reclassification: dict[str, Any] | None = None

        if triage == "no_llm_needed":
            if not baseline_id or baseline_id not in baselines:
                raise ValueError(f"Missing measured baseline {baseline_id!r} for {pair}")
            if pair not in BASELINE_MATCH_AUDIT:
                raise ValueError(f"Missing BASELINE_MATCH_AUDIT entry for baseline-citing outcome {pair}")
            baseline_cited_pairs.add(pair)
            b = baselines[baseline_id]
            match_type, match_reason = BASELINE_MATCH_AUDIT[pair]
            if match_type not in VALID_BASELINE_MATCHES:
                raise ValueError(f"Invalid baseline_match {match_type!r} for {pair}")
            baseline_match = match_type
            baseline_match_reason = match_reason
            b_ref = _baseline_ref_dict(b)
            passes_both_seeds = (
                b["dev_n"] >= 30
                and b["dev_failures"] == 0
                and b["val_n"] >= 30
                and b["val_failures"] == 0
            )
            if match_type == "direct" and passes_both_seeds:
                assigned_class = "no_llm_needed"
                class_basis = "measured_baseline"
                is_unmeasured_scriptable = False
                baseline_rec = b_ref
            else:
                assigned_class = "small_model_skill_or_tool"
                class_basis = "rubric_triage"
                is_unmeasured_scriptable = True
                proxy_baseline_rec = b_ref
                change_kind = "proxy_demotion" if match_type == "pattern_proxy" else "validation_failure_demotion"
                reclassification = {
                    "from_commit": PRIOR_AUDIT_COMMIT,
                    "change_kind": change_kind,
                    "from_class": "no_llm_needed",
                    "to_class": "small_model_skill_or_tool",
                    "from_unmeasured_scriptable": False,
                    "to_unmeasured_scriptable": True,
                    "reason": (
                        f"pattern_proxy ({baseline_id}): {match_reason}"
                        if match_type == "pattern_proxy"
                        else f"Baseline {baseline_id} failed dev/validation gate: dev={b['dev_failures']}/{b['dev_n']}, val={b['val_failures']}/{b['val_n']}."
                    ),
                }
        elif triage == "not_checkable":
            assigned_class = "not_checkable"
            class_basis = "rubric_triage"
        elif triage == "needs_larger_model":
            if pair in RETRIAGED_FROM_NEEDS_LARGER_MODEL:
                assigned_class = "small_model_skill_or_tool"
                class_basis = "rubric_triage"
                is_unmeasured_scriptable = True
                reclassification = {
                    "from_commit": PRIOR_AUDIT_COMMIT,
                    "change_kind": "classic_solver_retriage",
                    "from_class": "needs_larger_model",
                    "to_class": "small_model_skill_or_tool",
                    "from_unmeasured_scriptable": False,
                    "to_unmeasured_scriptable": True,
                    "reason": RETRIAGED_FROM_NEEDS_LARGER_MODEL[pair],
                }
            else:
                assigned_class = "needs_larger_model"
                class_basis = "rubric_triage"
        elif triage == "small_model_skill_or_tool":
            assigned_class = "small_model_skill_or_tool"
            class_basis = "rubric_triage"
            if pair in RETRIAGED_SMALL_TO_UNMEASURED_SCRIPTABLE:
                if is_unmeasured_scriptable:
                    raise ValueError(f"Outcome {pair} was already marked scriptable_candidate_unmeasured")
                is_unmeasured_scriptable = True
                reclassification = {
                    "from_commit": PRIOR_AUDIT_COMMIT,
                    "change_kind": "scriptable_flag_update",
                    "from_class": "small_model_skill_or_tool",
                    "to_class": "small_model_skill_or_tool",
                    "from_unmeasured_scriptable": False,
                    "to_unmeasured_scriptable": True,
                    "reason": RETRIAGED_SMALL_TO_UNMEASURED_SCRIPTABLE[pair],
                }
        else:
            raise ValueError(f"Unknown triage {triage!r} at {pair}")

        outcomes_rows.append(
            {
                "card_num": card_num,
                "outcome_idx": outcome_idx,
                "card_name": card["name"],
                "domain": card["domain"],
                "exhibit_fit": card["fit"],
                "outcome_text": outcome_text,
                "candidate_task": candidate_task,
                "checkable": bool(checkable),
                "checker_sketch": checker_sketch,
                "standard_or_reference": std_obj,
                "standard_basis": eff_std_basis,
                "not_checkable_reason": not_checkable_reason if not checkable else None,
                "class": assigned_class,
                "class_basis": class_basis,
                "scriptable_candidate_unmeasured": is_unmeasured_scriptable,
                "baseline_match": baseline_match,
                "baseline_match_reason": baseline_match_reason,
                "baseline": baseline_rec,
                "proxy_baseline": proxy_baseline_rec,
                "reclassification": reclassification,
                "p90_standards_family": p90_fam_ref,
                "notes": notes,
            }
        )

    extra_audit_keys = set(BASELINE_MATCH_AUDIT.keys()) - baseline_cited_pairs
    if extra_audit_keys:
        raise ValueError(f"Unused BASELINE_MATCH_AUDIT keys: {sorted(extra_audit_keys)}")
    for pair in RETRIAGED_FROM_NEEDS_LARGER_MODEL:
        if not any(r["card_num"] == pair[0] and r["outcome_idx"] == pair[1] and r["reclassification"] for r in outcomes_rows):
            raise ValueError(f"Unused RETRIAGED_FROM_NEEDS_LARGER_MODEL key: {pair}")
    for pair in RETRIAGED_SMALL_TO_UNMEASURED_SCRIPTABLE:
        if not any(r["card_num"] == pair[0] and r["outcome_idx"] == pair[1] and r["reclassification"] for r in outcomes_rows):
            raise ValueError(f"Unused RETRIAGED_SMALL_TO_UNMEASURED_SCRIPTABLE key: {pair}")

    outcomes_rows.sort(key=lambda r: (r["card_num"], r["outcome_idx"]))

    return {
        "schema_version": "1.1",
        "generated_date": "2026-11-28",
        "model_drafted_unreviewed": True,
        "audit_revision": {
            "prior_commit": PRIOR_AUDIT_COMMIT,
            "prior_no_llm_needed_count": PRIOR_NO_LLM_COUNT,
            "val_seed_prefix": VAL_SEED_PREFIX,
            "summary": (
                "Post-5b968f6 audit correction: separated direct baseline matches from pattern proxies, "
                "froze all 18 scripts and evaluated each on a second seed from the same synthetic generator (n=35, "
                "using deterministic seed counters to remove dev overlap wherever possible), recorded "
                "script_revised_after_failure provenance, and re-triaged all needs_larger_model and "
                "small_model_skill_or_tool rows against the classic-solver/scriptability rule."
            ),
        },
        "disclaimer": (
            "Task candidates and rubric-triaged classes (small_model_skill_or_tool, needs_larger_model, not_checkable) "
            "are model-drafted and unreviewed hypotheses. Only direct-match no_llm_needed rows are backed by executed "
            "frozen stdlib baseline scripts passing n=35 development and n=35 second-seed synthetic instances with 0 failures "
            "(assuming structured inputs; unstructured parsing is not covered; the second seed comes from the same synthetic "
            "generator and is not independent data). No LLM was run for this classification. "
            "The exhibit's 'fit' field (automate/assist/both) is the exhibit author's label and is NOT ground truth."
        ),
        "citation": "Clairvoyance Artisan Cards exhibit by hatcher, clairvoyanceai.com, from a critic's examples",
        "primary_unit_of_analysis": "outcome (600 outcomes across 200 role cards; a card is a role, not a task)",
        "rubric": RUBRIC_HEADER,
        "onet_reference": {
            "database": "O*NET 31.0",
            "url": ONET_31_URL,
            "sha256": ONET_31_SHA256,
            "mapping_note": (
                "Lexical title matching only (exact normalized primary title -> exact primary token set -> "
                "exact normalized reported/job title including parenthetical variants -> token-set Jaccard >= 0.60). "
                "This is a lexical mapping, not a validated crosswalk."
            ),
            "jaccard_threshold": ONET_JACCARD_THRESHOLD,
        },
        "p90_standards_families_reference": {
            "branch": STANDARDS_FAMILIES_BRANCH,
            "commit": STANDARDS_FAMILIES_COMMIT,
            "read_only": True,
            "verified_by_rerun": False,
        },
        "verified_standards": [
            {"name": k, "url": v, "http_status": 200, "verified_date": "2026-11-28"}
            for k, v in sorted(VERIFIED_STANDARDS.items())
        ],
        "baselines_measured": list(baselines.values()),
        "onet_card_mappings": [onet_mappings[i] for i in range(1, 201)],
        "outcomes": outcomes_rows,
    }


def modal_class_for_counts(counts: dict[str, int]) -> str:
    """Resolve modal class over a card's 3 outcomes; ties favor the more demanding class."""
    best_cls = "no_llm_needed"
    best_key = (-1, -1)
    for cls in VALID_CLASSES:
        key = (counts.get(cls, 0), CLASS_DEMAND_RANK[cls])
        if key > best_key:
            best_key = key
            best_cls = cls
    return best_cls


def render_cards_classified_csv(data: dict[str, Any], cards: list[dict[str, Any]]) -> str:
    """Render docs/critiques/clairvoyance/cards-classified.csv (200 rows) deterministically from JSON."""
    outcomes_by_card: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in data["outcomes"]:
        outcomes_by_card[int(row["card_num"])].append(row)
    onet_by_card = {int(m["card_num"]): m for m in data["onet_card_mappings"]}

    buf = io.StringIO()
    fieldnames = [
        "card_num",
        "card_name",
        "domain",
        "exhibit_fit",
        "count_no_llm_needed",
        "count_small_model_skill_or_tool",
        "count_needs_larger_model",
        "count_not_checkable",
        "modal_class",
        "onet_match_status",
        "onet_soc_codes",
        "onet_titles",
        "onet_match_method",
        "onet_match_score",
        "matched_taxonomy_kinds",
        "matched_p90_families",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for card in sorted(cards, key=lambda c: int(c["num"])):
        cnum = int(card["num"])
        c_rows = outcomes_by_card[cnum]
        cnt = Counter(r["class"] for r in c_rows)
        m = onet_by_card[cnum]
        soc_str = ";".join(o["soc_code"] for o in m["onet_occupations"])
        title_str = ";".join(o["title"] for o in m["onet_occupations"])
        kinds_str = ";".join(
            f"{k['kind_id']}({k['checker_plausible'] or '-'}:{k['frame_status']})"
            for k in m["taxonomy_kinds_top5"]
        )
        fams_str = ";".join(m["matched_p90_families"])
        writer.writerow(
            {
                "card_num": cnum,
                "card_name": card["name"],
                "domain": card["domain"],
                "exhibit_fit": card["fit"],
                "count_no_llm_needed": cnt["no_llm_needed"],
                "count_small_model_skill_or_tool": cnt["small_model_skill_or_tool"],
                "count_needs_larger_model": cnt["needs_larger_model"],
                "count_not_checkable": cnt["not_checkable"],
                "modal_class": modal_class_for_counts(cnt),
                "onet_match_status": m["match_status"],
                "onet_soc_codes": soc_str,
                "onet_titles": title_str,
                "onet_match_method": m["match_method"],
                "onet_match_score": f"{m['match_score']:.4f}" if m["matched"] else "",
                "matched_taxonomy_kinds": kinds_str,
                "matched_p90_families": fams_str,
            }
        )
    return buf.getvalue()


def compute_clairvoyance_stats(data: dict[str, Any], cards: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute all exact aggregate counts directly from outcomes-classified.json and cards.json."""
    outcomes = data["outcomes"]
    class_counts = Counter(r["class"] for r in outcomes)
    checkable_count = sum(1 for r in outcomes if r["checkable"])
    not_checkable_reasons = Counter(r["not_checkable_reason"] for r in outcomes if not r["checkable"])
    unmeasured_scriptable_count = sum(1 for r in outcomes if r.get("scriptable_candidate_unmeasured"))
    small_model_non_scriptable_count = sum(
        1 for r in outcomes if r["class"] == "small_model_skill_or_tool" and not r.get("scriptable_candidate_unmeasured")
    )

    direct_rows = [r for r in outcomes if r.get("baseline_match") == "direct"]
    proxy_rows = [r for r in outcomes if r.get("baseline_match") == "pattern_proxy"]
    measured_rows = [r for r in outcomes if r.get("baseline") is not None]

    distinct_scripts = data.get("baselines_measured", [])
    dev_total_instances = sum(int(b["dev_n"]) for b in distinct_scripts)
    dev_total_failures = sum(int(b["dev_failures"]) for b in distinct_scripts)
    val_total_instances = sum(int(b["val_n"]) for b in distinct_scripts)
    val_total_failures = sum(int(b["val_failures"]) for b in distinct_scripts)
    revised_scripts = [b["baseline_id"] for b in distinct_scripts if b.get("script_revised_after_failure") is True]
    overlapping_scripts = [
        {"baseline_id": b["baseline_id"], "overlap": int(b.get("dev_val_overlap", 0)), "val_n": int(b["val_n"])}
        for b in distinct_scripts
        if int(b.get("dev_val_overlap", 0)) > 0
    ]
    non_distinct_val_scripts = [
        {"baseline_id": b["baseline_id"], "val_distinct_n": int(b.get("val_distinct_n", b["val_n"])), "val_n": int(b["val_n"])}
        for b in distinct_scripts
        if int(b.get("val_distinct_n", b["val_n"])) < int(b["val_n"])
    ]

    reclass_kinds = Counter(
        r["reclassification"]["change_kind"]
        for r in outcomes
        if isinstance(r.get("reclassification"), dict)
    )
    total_class_changes = sum(
        1
        for r in outcomes
        if isinstance(r.get("reclassification"), dict)
        and r["reclassification"]["from_class"] != r["reclassification"]["to_class"]
    )
    total_logged_changes = sum(reclass_kinds.values())

    domains = sorted({c["domain"] for c in cards})
    domain_x_class: dict[str, dict[str, int]] = {
        d: {cls: 0 for cls in VALID_CLASSES} for d in domains
    }
    fit_order = ("automate", "both", "assist")
    fit_x_class: dict[str, dict[str, int]] = {
        f: {cls: 0 for cls in VALID_CLASSES} for f in fit_order
    }
    for r in outcomes:
        domain_x_class[r["domain"]][r["class"]] += 1
        fit_x_class[r["exhibit_fit"]][r["class"]] += 1

    outcomes_by_card: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in outcomes:
        outcomes_by_card[int(r["card_num"])].append(r)
    modal_counts = Counter(
        modal_class_for_counts(Counter(r["class"] for r in outcomes_by_card[int(c["num"])]))
        for c in cards
    )

    onet_maps = data["onet_card_mappings"]
    mapped_cards = [m for m in onet_maps if m["matched"]]
    unmapped_cards = [m for m in onet_maps if not m["matched"]]
    cards_with_tax = sum(1 for m in mapped_cards if m["taxonomy_kinds_top5"])
    cards_with_p90_fam = sum(1 for m in mapped_cards if m["matched_p90_families"])
    match_method_counts = Counter(m["match_method"] for m in onet_maps)

    audit_rev = data.get("audit_revision") or {}

    return {
        "total_cards": len(cards),
        "total_outcomes": len(outcomes),
        "class_counts": {cls: class_counts[cls] for cls in VALID_CLASSES},
        "checkable_count": checkable_count,
        "not_checkable_count": len(outcomes) - checkable_count,
        "not_checkable_reasons": dict(sorted(not_checkable_reasons.items())),
        "unmeasured_scriptable_count": unmeasured_scriptable_count,
        "small_model_non_scriptable_count": small_model_non_scriptable_count,
        "direct_baseline_count": len(direct_rows),
        "pattern_proxy_count": len(proxy_rows),
        "total_baseline_cited_count": len(direct_rows) + len(proxy_rows),
        "measured_outcome_count": len(measured_rows),
        "distinct_baseline_scripts": len(distinct_scripts),
        "dev_total_instances": dev_total_instances,
        "dev_total_failures": dev_total_failures,
        "val_total_instances": val_total_instances,
        "val_total_failures": val_total_failures,
        "revised_scripts": revised_scripts,
        "overlapping_scripts": overlapping_scripts,
        "non_distinct_val_scripts": non_distinct_val_scripts,
        "prior_no_llm_needed_count": int(audit_rev.get("prior_no_llm_needed_count", PRIOR_NO_LLM_COUNT)),
        "prior_audit_commit": str(audit_rev.get("prior_commit", PRIOR_AUDIT_COMMIT)),
        "reclassification_counts": {
            "proxy_demotion": reclass_kinds["proxy_demotion"],
            "validation_failure_demotion": reclass_kinds["validation_failure_demotion"],
            "classic_solver_retriage": reclass_kinds["classic_solver_retriage"],
            "scriptable_flag_update": reclass_kinds["scriptable_flag_update"],
            "total_class_changes": total_class_changes,
            "total_logged_changes": total_logged_changes,
        },
        "domains": domains,
        "domain_x_class": domain_x_class,
        "fit_order": list(fit_order),
        "fit_x_class": fit_x_class,
        "modal_counts": {cls: modal_counts[cls] for cls in VALID_CLASSES},
        "mapped_cards_count": len(mapped_cards),
        "unmapped_cards_count": len(unmapped_cards),
        "unmapped_card_names": [f"#{m['card_num']} {m['card_name']}" for m in unmapped_cards],
        "cards_with_taxonomy_match": cards_with_tax,
        "cards_with_p90_family_match": cards_with_p90_fam,
        "match_method_counts": dict(sorted(match_method_counts.items())),
    }


def render_limitations_paragraph_md(stats: dict[str, Any]) -> str:
    """Render the mandatory four-part audit limitations paragraph shared by SUMMARY.md, CRITIQUES.md, and OBJECTIONS.md."""
    n_out = stats["total_outcomes"]
    direct_n = stats["direct_baseline_count"]
    proxy_n = stats["pattern_proxy_count"]
    prior_n = stats["prior_no_llm_needed_count"]
    prior_commit = stats["prior_audit_commit"]
    rc = stats["reclassification_counts"]
    ov_list = stats.get("overlapping_scripts") or []
    if ov_list:
        ov_detail = ", ".join(
            f"`{item['baseline_id']}` ({item['overlap']} of {item['val_n']} duplicate dev instances)"
            for item in ov_list
        )
        val_overlap_note = (
            f"17 of 18 scripts achieved 35/35 distinct second-seed instances with 0 dev overlap using deterministic seed counters, "
            f"whereas {ov_detail} because its frozen generator draws from 3 fixed color pairs per index"
        )
    else:
        val_overlap_note = "all 18 scripts achieved 35/35 distinct second-seed instances with 0 dev overlap"
    return (
        "**Methodological limitations and audit correction (read alongside all counts):** "
        "(a) Every `candidate_task` is formulated over structured input (JSON/tables in, JSON out), so the often-LLM-needing "
        "step of turning messy real-world workplace inputs into structured records is **not** covered by any `no_llm_needed` label; "
        "(b) all baseline instances are synthetic and were written by the same job that authored the 18 frozen scripts—the validation "
        f"run is a **second seed from the same generator, not independent data** ({val_overlap_note}; and `numeric_anomaly_detect.py` "
        "is transparently flagged `script_revised_after_failure = true` after initial dev-seed failures); "
        "(c) pattern-proxy evidence (`proxy_baseline`) demonstrates that a computational pattern is scriptable on another task and is "
        "**not** a direct measurement of the outcome it is attached to; and "
        f"(d) the earlier `{prior_n}/{n_out}` (`{prior_n / n_out * 100:.1f}%`) `no_llm_needed` figure at commit `{prior_commit}` "
        "was an overstatement because it credited pattern-proxy scripts as direct measurements—it is replaced here by "
        f"**{direct_n}/{n_out} ({direct_n / n_out * 100:.1f}%) direct-match** `no_llm_needed` outcomes, while the "
        f"**{proxy_n}/{n_out} ({proxy_n / n_out * 100:.1f}%) pattern-proxy** outcomes are reclassified to "
        "`small_model_skill_or_tool` (`scriptable_candidate_unmeasured = true`, with `proxy_baseline` preserved), alongside "
        f"{rc['classic_solver_retriage']} bounded-algorithm outcomes moved out of `needs_larger_model` and "
        f"{rc['scriptable_flag_update']} existing `small_model_skill_or_tool` outcomes flagged `scriptable_candidate_unmeasured = true` "
        "(see `docs/critiques/clairvoyance/RECLASSIFICATION-LOG.md`)."
    )


def render_summary_tables_md(stats: dict[str, Any]) -> str:
    """Render reusable Markdown summary tables shared by SUMMARY.md and CRITIQUES.md."""
    cc = stats["class_counts"]
    n_out = stats["total_outcomes"]
    lines: list[str] = [
        "### Outcome Classification (Primary Unit: 600 Outcomes)",
        "",
        "| Class | Outcomes | Share | Basis |",
        "| --- | ---: | ---: | --- |",
        (
            f"| `no_llm_needed` | {cc['no_llm_needed']} | {cc['no_llm_needed'] / n_out * 100:.1f}% | "
            f"`measured_baseline` (direct match only; {stats['distinct_baseline_scripts']} frozen stdlib scripts, "
            f"dev {stats['dev_total_failures']}/{stats['dev_total_instances']} & val {stats['val_total_failures']}/{stats['val_total_instances']} failures) |"
        ),
        (
            f"| `small_model_skill_or_tool` | {cc['small_model_skill_or_tool']} | {cc['small_model_skill_or_tool'] / n_out * 100:.1f}% | "
            f"`rubric_triage` (hypothesis; {stats['small_model_non_scriptable_count']} non-scriptable + "
            f"{stats['unmeasured_scriptable_count']} unmeasured scriptable candidates incl. {stats['pattern_proxy_count']} pattern proxies) |"
        ),
        (
            f"| `needs_larger_model` | {cc['needs_larger_model']} | {cc['needs_larger_model'] / n_out * 100:.1f}% | "
            "`rubric_triage` (hypothesis; broad knowledge / code or legal generation / long-context synthesis; no larger model run) |"
        ),
        f"| `not_checkable` | {cc['not_checkable']} | {cc['not_checkable'] / n_out * 100:.1f}% | `rubric_triage` (no objective acceptance test) |",
        f"| **Total** | **{n_out}** | **100.0%** | **Checkable candidates: {stats['checkable_count']}/{n_out} ({stats['checkable_count'] / n_out * 100:.1f}%)** |",
        "",
        "### Outcomes by Domain × Class",
        "",
        "| Domain | `no_llm_needed` | `small_model_skill_or_tool` | `needs_larger_model` | `not_checkable` | Total |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for dom in stats["domains"]:
        row = stats["domain_x_class"][dom]
        tot = sum(row.values())
        lines.append(
            f"| {dom} | {row['no_llm_needed']} | {row['small_model_skill_or_tool']} | "
            f"{row['needs_larger_model']} | {row['not_checkable']} | {tot} |"
        )
    lines.append(
        f"| **Total** | **{cc['no_llm_needed']}** | **{cc['small_model_skill_or_tool']}** | "
        f"**{cc['needs_larger_model']}** | **{cc['not_checkable']}** | **{n_out}** |"
    )
    lines.extend(
        [
            "",
            "### Exhibit Author's `fit` Label × Project 90 Outcome Class",
            "",
            "*The exhibit's `fit` label (`automate`, `both`, `assist`) is the exhibit author's label and is not ground truth for Project 90.*",
            "",
            "| Exhibit `fit` (Cards) | `no_llm_needed` | `small_model_skill_or_tool` | `needs_larger_model` | `not_checkable` | Outcomes |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    fit_card_counts = {"automate": 12, "both": 75, "assist": 113}
    for fit in stats["fit_order"]:
        row = stats["fit_x_class"][fit]
        tot = sum(row.values())
        lines.append(
            f"| `{fit}` ({fit_card_counts[fit]}) | {row['no_llm_needed']} | {row['small_model_skill_or_tool']} | "
            f"{row['needs_larger_model']} | {row['not_checkable']} | {tot} |"
        )
    return "\n".join(lines)


def render_summary_md(data: dict[str, Any], cards: list[dict[str, Any]]) -> str:
    """Render docs/critiques/clairvoyance/SUMMARY.md deterministically from JSON."""
    stats = compute_clairvoyance_stats(data, cards)
    mc = stats["modal_counts"]
    ncr = stats["not_checkable_reasons"]
    rc = stats["reclassification_counts"]
    direct_by_bid = Counter(
        r["baseline"]["baseline_id"] for r in data["outcomes"] if r.get("baseline") is not None
    )
    proxy_by_bid = Counter(
        r["proxy_baseline"]["baseline_id"] for r in data["outcomes"] if r.get("proxy_baseline") is not None
    )

    lines: list[str] = [
        "# Clairvoyance Artisan Cards — P90 Task Classification Summary",
        "",
        f"**Source:** {data['citation']} ([PROVENANCE.md](PROVENANCE.md)).",
        "",
        f"**Status:** {data['disclaimer']}",
        "",
        "**Primary unit of analysis:** The **outcome (600 outcomes across 200 role cards)**, because each card represents an occupational role rather than a single task.",
        "",
        render_limitations_paragraph_md(stats),
        "",
        render_summary_tables_md(stats),
        "",
        "### Audit Reclassification Summary (Post-`5b968f6` Correction Pass)",
        "",
        "Complete row-by-row record of every moved or updated outcome: [`RECLASSIFICATION-LOG.md`](RECLASSIFICATION-LOG.md).",
        "",
        "| Change Category | Rows | From -> To |",
        "| --- | ---: | --- |",
        f"| Pattern-proxy demotions | {rc['proxy_demotion']} | `no_llm_needed` -> `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`, `proxy_baseline` preserved) |",
        f"| Validation-seed failure demotions | {rc['validation_failure_demotion']} | `no_llm_needed` -> `small_model_skill_or_tool` |",
        f"| Bounded-solver re-triage | {rc['classic_solver_retriage']} | `needs_larger_model` -> `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`) |",
        f"| Structured-input flag updates | {rc['scriptable_flag_update']} | `small_model_skill_or_tool` (`scriptable_candidate_unmeasured: false -> true`) |",
        f"| **Total class changes** | **{rc['total_class_changes']}** | **Total rows logged in `RECLASSIFICATION-LOG.md`: {rc['total_logged_changes']}** |",
        "",
        "### Non-Checkable Reason Breakdown",
        "",
        "| Reason | Outcomes |",
        "| --- | ---: |",
    ]
    for reason, cnt in ncr.items():
        lines.append(f"| `{reason}` | {cnt} |")

    lines.extend(
        [
            "",
            "### Frozen Code-Only Baselines: Direct Matches vs. Pattern Proxies (Dev & Second-Seed Synthetic Splits)",
            "",
            f"- **Prior overstatement (`{stats['prior_audit_commit']}`):** `{stats['prior_no_llm_needed_count']}/{stats['total_outcomes']}` outcomes were previously credited as `no_llm_needed` without separating direct matches from pattern proxies.",
            f"- **Corrected direct-match `no_llm_needed` outcomes:** **{stats['direct_baseline_count']} / {stats['total_outcomes']}** ({stats['direct_baseline_count'] / stats['total_outcomes'] * 100:.1f}%) — backed by direct-match frozen scripts passing both dev and second-seed synthetic splits with 0 failures.",
            f"- **Pattern-proxy outcomes (reclassified to `small_model_skill_or_tool`):** **{stats['pattern_proxy_count']} / {stats['total_outcomes']}** ({stats['pattern_proxy_count'] / stats['total_outcomes'] * 100:.1f}%) — preserved in `proxy_baseline` with `scriptable_candidate_unmeasured = true`.",
            f"- **Total unmeasured scriptable candidates in `small_model_skill_or_tool`:** **{stats['unmeasured_scriptable_count']}** ({stats['pattern_proxy_count']} pattern-proxy + {rc['classic_solver_retriage']} re-triaged from `needs_larger_model` + {stats['unmeasured_scriptable_count'] - stats['pattern_proxy_count'] - rc['classic_solver_retriage']} originally in `small_model_skill_or_tool`).",
            f"- **Distinct frozen stdlib scripts run:** {stats['distinct_baseline_scripts']} scripts × 35 dev instances ({stats['dev_total_failures']}/{stats['dev_total_instances']} failures) + 35 second-seed synthetic instances from `{VAL_SEED_PREFIX}:<baseline_id>[:<counter>]` ({stats['val_total_failures']}/{stats['val_total_instances']} failures; second seed from the same generator, not independent data; 17/18 scripts have 35 distinct / 0 dev overlap, `wcag_html_audit` has 35 distinct / 11 dev overlap).",
            f"- **Scripts revised after initial dev failure (`script_revised_after_failure = true`):** {len(stats['revised_scripts'])} (`{', '.join(stats['revised_scripts']) if stats['revised_scripts'] else 'none'}`).",
            "",
            "| Baseline Script | Direct | Proxy | Dev (fail/n) | Val 2nd-Seed (fail/n, dist, ovlp) | Val Seed Source (`seed`) | Revised After Failure | SHA-256 (prefix) |",
            "| --- | ---: | ---: | ---: | ---: | --- | :---: | --- |",
        ]
    )
    for b in data["baselines_measured"]:
        bid = b["baseline_id"]
        rev_flag = "true" if b["script_revised_after_failure"] is True else str(b["script_revised_after_failure"]).lower()
        lines.append(
            f"| `{b['script_path']}` | {direct_by_bid[bid]} | {proxy_by_bid[bid]} | "
            f"{b['dev_failures']}/{b['dev_n']} | {b['val_failures']}/{b['val_n']} ({b['val_distinct_n']} dist, {b['dev_val_overlap']} ovlp) | "
            f"`{b['val_seed_source']}` (`{b['val_seed']}`) | `{rev_flag}` | `{b['sha256'][:12]}` |"
        )

    lines.extend(
        [
            "",
            "### Per-Card Roll-Up & O*NET 31.0 Lexical Mapping (200 Role Cards)",
            "",
            "Full 200-row table: [`cards-classified.csv`](cards-classified.csv). Modal class tie-breaking resolves toward the more demanding class (`not_checkable > needs_larger_model > small_model_skill_or_tool > no_llm_needed`).",
            "",
            f"- **Modal class across 200 cards:** `not_checkable`: {mc['not_checkable']}, `needs_larger_model`: {mc['needs_larger_model']}, `small_model_skill_or_tool`: {mc['small_model_skill_or_tool']}, `no_llm_needed`: {mc['no_llm_needed']}.",
            f"- **O*NET 31.0 lexical mapping:** **{stats['mapped_cards_count']} / 200** cards matched; **{stats['unmapped_cards_count']} / 200** cards left unmatched (lexical mapping only, not a validated crosswalk; Jaccard threshold `{ONET_JACCARD_THRESHOLD}`).",
            f"- **Intersection with Project 90 DWA taxonomy (`taxonomy-kinds.tsv`):** {stats['cards_with_taxonomy_match']} / {stats['mapped_cards_count']} matched cards linked to >= 1 taxonomy kind; {stats['cards_with_p90_family_match']} / {stats['mapped_cards_count']} linked to >= 1 P90 standards family via IWA prefix.",
            f"- **Match methods:** " + ", ".join(f"`{k}`: {v}" for k, v in stats["match_method_counts"].items()) + ".",
            f"- **Unmatched cards ({stats['unmapped_cards_count']}):** " + ", ".join(stats["unmapped_card_names"]) + ".",
            "",
            "### Additional Limitations",
            "",
            "1. **Roles are not tasks:** Each card is an occupational role summarized by three short descriptive phrases rather than formal task specifications.",
            "2. **Model-drafted and unreviewed candidates:** Every one-sentence `candidate_task` and every rubric-triaged label (`small_model_skill_or_tool`, `needs_larger_model`, `not_checkable`) is an unreviewed draft hypothesis.",
            "3. **No LLM runs performed:** Neither `<= 3B` nor larger-model evaluations were executed for this classification; only direct-match `no_llm_needed` outcomes are empirically measured.",
            "4. **Exhibit `fit` labels are not ground truth:** `automate` / `assist` / `both` reflect the exhibit author's assessment and are reported solely for comparison.",
            "5. **Lexical O*NET mapping:** Card-name-to-O*NET-SOC linking uses deterministic string/token matching (threshold 0.60) and is not a human-validated occupational crosswalk.",
            "",
        ]
    )
    return "\n".join(lines)


def _escape_md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def render_reclassification_log_md(data: dict[str, Any]) -> str:
    """Render docs/critiques/clairvoyance/RECLASSIFICATION-LOG.md deterministically from outcomes-classified.json."""
    moved = [r for r in data["outcomes"] if isinstance(r.get("reclassification"), dict)]
    proxy_rows = [r for r in moved if r["reclassification"]["change_kind"] in {"proxy_demotion", "validation_failure_demotion"}]
    solver_rows = [r for r in moved if r["reclassification"]["change_kind"] == "classic_solver_retriage"]
    flag_rows = [r for r in moved if r["reclassification"]["change_kind"] == "scriptable_flag_update"]

    lines: list[str] = [
        "# Clairvoyance Audit Reclassification Log",
        "",
        f"Generated deterministically from [`outcomes-classified.json`](outcomes-classified.json) comparing the post-audit classification against commit `{PRIOR_AUDIT_COMMIT}`.",
        "",
        "## Summary Counts",
        "",
        "| Change Category | Rows | From | To |",
        "| --- | ---: | --- | --- |",
        f"| Pattern-proxy demotions (and validation-gate demotions) | {len(proxy_rows)} | `no_llm_needed` | `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`, `proxy_baseline` preserved) |",
        f"| Bounded-solver re-triage from `needs_larger_model` | {len(solver_rows)} | `needs_larger_model` | `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`) |",
        f"| Structured-input scriptability flag updates | {len(flag_rows)} | `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=false`) | `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`) |",
        f"| **Total rows logged** | **{len(moved)}** | **{len(proxy_rows) + len(solver_rows)} class changes** | **{len(flag_rows)} within-class flag updates** |",
        "",
        f"## 1. Moved Out of `no_llm_needed` ({len(proxy_rows)} rows)",
        "",
        "| Card | Outcome | Role & Outcome Phrase | From | To | Reason |",
        "| ---: | ---: | --- | --- | --- | --- |",
    ]
    for r in proxy_rows:
        rc = r["reclassification"]
        label = _escape_md_cell(f"{r['card_name']}: {r['outcome_text']}")
        lines.append(
            f"| {r['card_num']} | {r['outcome_idx']} | {label} | `{rc['from_class']}` | "
            f"`{rc['to_class']}` (`scriptable_candidate_unmeasured=true`) | {_escape_md_cell(rc['reason'])} |"
        )

    lines.extend(
        [
            "",
            f"## 2. Moved Out of `needs_larger_model` ({len(solver_rows)} rows)",
            "",
            "| Card | Outcome | Role & Outcome Phrase | From | To | Reason |",
            "| ---: | ---: | --- | --- | --- | --- |",
        ]
    )
    for r in solver_rows:
        rc = r["reclassification"]
        label = _escape_md_cell(f"{r['card_name']}: {r['outcome_text']}")
        lines.append(
            f"| {r['card_num']} | {r['outcome_idx']} | {label} | `{rc['from_class']}` | "
            f"`{rc['to_class']}` (`scriptable_candidate_unmeasured=true`) | {_escape_md_cell(rc['reason'])} |"
        )

    lines.extend(
        [
            "",
            f"## 3. Updated Within `small_model_skill_or_tool` to `scriptable_candidate_unmeasured=true` ({len(flag_rows)} rows)",
            "",
            "| Card | Outcome | Role & Outcome Phrase | From | To | Reason |",
            "| ---: | ---: | --- | --- | --- | --- |",
        ]
    )
    for r in flag_rows:
        rc = r["reclassification"]
        label = _escape_md_cell(f"{r['card_name']}: {r['outcome_text']}")
        lines.append(
            f"| {r['card_num']} | {r['outcome_idx']} | {label} | "
            "`small_model_skill_or_tool` (`scriptable_candidate_unmeasured=false`) | "
            f"`small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`) | {_escape_md_cell(rc['reason'])} |"
        )
    lines.append("")
    return "\n".join(lines)


def validate_clairvoyance_artifacts(root: Path) -> list[str]:
    """Validate cards.json, outcomes-classified.json, frozen baseline dev+val reruns, CSV, SUMMARY.md, and RECLASSIFICATION-LOG.md."""
    errors: list[str] = []
    cdir = clairvoyance_dir(root)
    cards_path = cdir / "cards.json"
    outcomes_path = cdir / "outcomes-classified.json"
    csv_path = cdir / "cards-classified.csv"
    summary_path = cdir / "SUMMARY.md"
    reclass_path = cdir / "RECLASSIFICATION-LOG.md"

    if not cards_path.is_file():
        return ["Missing docs/critiques/clairvoyance/cards.json"]
    if not outcomes_path.is_file():
        return ["Missing docs/critiques/clairvoyance/outcomes-classified.json"]

    cards = json.loads(cards_path.read_text(encoding="utf-8"))
    if len(cards) != 200:
        errors.append(f"cards.json must have 200 cards, got {len(cards)}")
    nums = [c.get("num") for c in cards]
    if nums != list(range(1, 201)):
        errors.append("cards.json must contain card numbers 1..200 each once in order")
    for c in cards:
        extra = set(c.keys()) - ALLOWED_CARD_KEYS
        missing = ALLOWED_CARD_KEYS - set(c.keys())
        if extra or missing:
            errors.append(f"cards.json card {c.get('num')}: invalid keys extra={sorted(extra)} missing={sorted(missing)}")
        if len(c.get("outcomes", [])) != 3:
            errors.append(f"cards.json card {c.get('num')}: expected 3 outcomes")

    data = json.loads(outcomes_path.read_text(encoding="utf-8"))
    outcomes = data.get("outcomes", [])
    if len(outcomes) != 600:
        errors.append(f"outcomes-classified.json must have 600 outcomes, got {len(outcomes)}")

    live_baselines = run_all_baselines(root)
    recorded_baselines = {b["baseline_id"]: b for b in data.get("baselines_measured", [])}
    if set(recorded_baselines.keys()) != set(live_baselines.keys()):
        errors.append("baselines_measured IDs do not match scripts in docs/critiques/clairvoyance/baselines/")
    else:
        for bid, lb in live_baselines.items():
            rb = recorded_baselines[bid]
            for key in ("sha256", "dev_n", "dev_failures", "dev_seed", "val_n", "val_failures", "val_seed", "val_seed_source"):
                if rb.get(key) != lb.get(key):
                    errors.append(f"Baseline {bid} mismatch on {key}: recorded={rb.get(key)!r} live={lb.get(key)!r}")
            if rb.get("script_revised_after_failure") not in {True, False, "unknown"}:
                errors.append(f"Baseline {bid}: invalid script_revised_after_failure={rb.get('script_revised_after_failure')!r}")

    seen_pairs: set[tuple[int, int]] = set()
    for row in outcomes:
        pair = (int(row.get("card_num", -1)), int(row.get("outcome_idx", -1)))
        seen_pairs.add(pair)
        cls = row.get("class")
        basis = row.get("class_basis")
        bmatch = row.get("baseline_match")
        breason = row.get("baseline_match_reason")

        if cls not in VALID_CLASSES:
            errors.append(f"Outcome {pair}: invalid class {cls!r}")
        if basis not in VALID_CLASS_BASES:
            errors.append(f"Outcome {pair}: invalid class_basis {basis!r}")
        if bmatch is not None:
            if bmatch not in VALID_BASELINE_MATCHES:
                errors.append(f"Outcome {pair}: invalid baseline_match {bmatch!r}")
            if not (isinstance(breason, str) and breason.strip()):
                errors.append(f"Outcome {pair}: baseline_match={bmatch!r} requires non-empty baseline_match_reason")

        if cls == "no_llm_needed":
            if basis != "measured_baseline":
                errors.append(f"Outcome {pair}: no_llm_needed must have class_basis='measured_baseline'")
            if bmatch != "direct":
                errors.append(f"Outcome {pair}: no_llm_needed must have baseline_match='direct', got {bmatch!r}")
            if row.get("proxy_baseline") is not None:
                errors.append(f"Outcome {pair}: no_llm_needed must not carry proxy_baseline")
            if row.get("scriptable_candidate_unmeasured") is not False:
                errors.append(f"Outcome {pair}: no_llm_needed must have scriptable_candidate_unmeasured=false")
            b = row.get("baseline")
            if not isinstance(b, dict):
                errors.append(f"Outcome {pair}: no_llm_needed missing baseline object")
            else:
                bid = b.get("baseline_id")
                if b.get("dev_n", 0) < 30 or b.get("dev_failures", 1) != 0:
                    errors.append(f"Outcome {pair}: dev baseline must have dev_n>=30 and dev_failures==0, got {b}")
                if b.get("val_n", 0) < 30 or b.get("val_failures", 1) != 0:
                    errors.append(f"Outcome {pair}: val baseline must have val_n>=30 and val_failures==0, got {b}")
                if bid not in live_baselines:
                    errors.append(f"Outcome {pair}: unknown baseline_id {bid!r}")
                else:
                    lb = live_baselines[bid]
                    if (
                        lb["sha256"] != b.get("sha256")
                        or lb["dev_failures"] != 0
                        or lb["val_failures"] != 0
                        or lb["dev_n"] != b.get("dev_n")
                        or lb["val_n"] != b.get("val_n")
                    ):
                        errors.append(f"Outcome {pair}: live baseline rerun mismatch for {bid}")

        if bmatch == "pattern_proxy":
            if cls != "small_model_skill_or_tool":
                errors.append(f"Outcome {pair}: pattern_proxy row must be small_model_skill_or_tool, got {cls!r}")
            if basis != "rubric_triage":
                errors.append(f"Outcome {pair}: pattern_proxy row must have class_basis='rubric_triage'")
            if row.get("scriptable_candidate_unmeasured") is not True:
                errors.append(f"Outcome {pair}: pattern_proxy row must have scriptable_candidate_unmeasured=true")
            if row.get("baseline") is not None:
                errors.append(f"Outcome {pair}: pattern_proxy row must have baseline=null (use proxy_baseline)")
            pb = row.get("proxy_baseline")
            if not isinstance(pb, dict) or pb.get("baseline_id") not in live_baselines:
                errors.append(f"Outcome {pair}: pattern_proxy row missing valid proxy_baseline")
            else:
                lb = live_baselines[pb["baseline_id"]]
                if lb["sha256"] != pb.get("sha256") or lb["dev_failures"] != pb.get("dev_failures") or lb["val_failures"] != pb.get("val_failures"):
                    errors.append(f"Outcome {pair}: proxy_baseline live rerun mismatch for {pb['baseline_id']}")

        if cls == "not_checkable":
            if row.get("checkable") is not False:
                errors.append(f"Outcome {pair}: not_checkable row must have checkable=false")
            if row.get("not_checkable_reason") not in VALID_NOT_CHECKABLE_REASONS:
                errors.append(f"Outcome {pair}: invalid not_checkable_reason {row.get('not_checkable_reason')!r}")
        else:
            if row.get("checkable") is not True:
                errors.append(f"Outcome {pair}: checkable class {cls} must have checkable=true")
            if row.get("standard_basis") not in VALID_STANDARD_BASES:
                errors.append(f"Outcome {pair}: invalid standard_basis {row.get('standard_basis')!r}")

    if len(seen_pairs) != 600:
        errors.append(f"Expected 600 unique (card_num, outcome_idx) pairs, got {len(seen_pairs)}")

    # Check CSV, SUMMARY.md, and RECLASSIFICATION-LOG.md sync
    expected_csv = render_cards_classified_csv(data, cards)
    if not csv_path.is_file() or csv_path.read_text(encoding="utf-8") != expected_csv:
        errors.append("docs/critiques/clairvoyance/cards-classified.csv is missing or out of sync")

    expected_summary = render_summary_md(data, cards)
    if not summary_path.is_file() or summary_path.read_text(encoding="utf-8") != expected_summary:
        errors.append("docs/critiques/clairvoyance/SUMMARY.md is missing or out of sync")

    expected_reclass = render_reclassification_log_md(data)
    if not reclass_path.is_file() or reclass_path.read_text(encoding="utf-8") != expected_reclass:
        errors.append("docs/critiques/clairvoyance/RECLASSIFICATION-LOG.md is missing or out of sync")

    return errors


def build_clairvoyance_artifacts(root: Path, onet_zip_path: Path = Path("/tmp/onet-31.0/db_31_0_text.zip")) -> dict[str, Any]:
    """Generate outcomes-classified.json, cards-classified.csv, SUMMARY.md, and RECLASSIFICATION-LOG.md."""
    cdir = clairvoyance_dir(root)
    cards = json.loads((cdir / "cards.json").read_text(encoding="utf-8"))
    data = build_outcomes_classified(root, onet_zip_path=onet_zip_path)
    (cdir / "outcomes-classified.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (cdir / "cards-classified.csv").write_text(render_cards_classified_csv(data, cards), encoding="utf-8")
    (cdir / "SUMMARY.md").write_text(render_summary_md(data, cards), encoding="utf-8")
    (cdir / "RECLASSIFICATION-LOG.md").write_text(render_reclassification_log_md(data), encoding="utf-8")
    return compute_clairvoyance_stats(data, cards)
