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
STANDARDS_FAMILIES_COMMIT = "8b1dff81289e287dd1019096f2c305684e50aebc"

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
        "Assigned ONLY when a plain stdlib script was actually executed and passed its independent checker "
        "with 0 failures across >= 30 distinct synthetic instances (class_basis = 'measured_baseline'). "
        "Unmeasured scriptable candidates are NEVER assigned no_llm_needed."
    ),
    "small_model_skill_or_tool": (
        "Checkable, bounded-size input whose output is not produced by a measured plain script here "
        "(messy-text extraction, closed-set classification, constrained drafting with deterministic checks, "
        "or tool-assisted lookup/validation; also holds unmeasured scriptable candidates flagged with "
        "scriptable_candidate_unmeasured = true). class_basis = 'rubric_triage' (hypothesis for P90 <=3B pipeline; "
        "no model was run)."
    ),
    "needs_larger_model": (
        "Checkable in principle, but requires broad domain/world knowledge, long-context multi-document synthesis, "
        "combinatorial planning, or open-ended technical/code/legal generation not expected of a <= 3B model. "
        "class_basis = 'rubric_triage' (explicit hypothesis; no larger-model run performed)."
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


def run_all_baselines(root: Path) -> dict[str, dict[str, Any]]:
    """Execute every stdlib baseline script in docs/critiques/clairvoyance/baselines/*.py and record results."""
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
        seed = int(mod.SEED)
        n = int(mod.N_INSTANCES)
        instances = mod.generate_instances(seed=seed, n=n)
        if len(instances) != n:
            raise ValueError(f"{bid}: generate_instances returned {len(instances)} != {n}")
        # Verify distinct inputs
        input_hashes = {hashlib.sha256(json.dumps(inst["input"], sort_keys=True).encode("utf-8")).hexdigest() for inst in instances}
        if len(input_hashes) < n:
            raise ValueError(f"{bid}: synthetic instances are not all distinct ({len(input_hashes)}/{n})")

        failures = 0
        fail_notes: list[str] = []
        for inst in instances:
            out = mod.solve(inst["input"])
            passed, reason = mod.check(inst["input"], out, inst["expected"])
            if not passed:
                failures += 1
                if len(fail_notes) < 5:
                    fail_notes.append(f"{inst['id']}: {reason}")

        rel_path = path.relative_to(root).as_posix()
        results[bid] = {
            "baseline_id": bid,
            "script_path": rel_path,
            "sha256": sha,
            "n": n,
            "failures": failures,
            "instance_seed": seed,
            "checker": str(mod.CHECKER_DESC),
            "p90_family_id": getattr(mod, "P90_FAMILY_ID", None),
            "failure_samples": fail_notes,
        }
    return results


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

    # Index exact normalized primary titles and exact normalized reported/job titles (including parenthetical variants)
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
            # Deduplicate by SOC code preserving order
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

        # Intersect matched occupation DWAs with taxonomy-kinds.tsv and P90 families
        dwas_union: list[str] = []
        for soc, _ot in matched_socs:
            for d in soc_to_dwas.get(soc, []):
                if d not in dwas_union:
                    dwas_union.append(d)

        # Prioritize checkable kinds (Y, then W, then N, then blank) deterministically by kind_id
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
    """Run all baselines, perform O*NET 31.0 lexical mapping, and build outcomes-classified.json data."""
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

        # Enforce strict baseline rule: no_llm_needed ONLY when measured baseline ran with n>=30 and failures==0
        baseline_rec = None
        if triage == "no_llm_needed":
            if not baseline_id or baseline_id not in baselines:
                raise ValueError(f"Missing measured baseline {baseline_id!r} for {pair}")
            b = baselines[baseline_id]
            baseline_rec = {
                "baseline_id": b["baseline_id"],
                "script_path": b["script_path"],
                "sha256": b["sha256"],
                "n": b["n"],
                "failures": b["failures"],
                "instance_seed": b["instance_seed"],
                "checker": b["checker"],
            }
            if b["n"] >= 30 and b["failures"] == 0:
                assigned_class = "no_llm_needed"
                class_basis = "measured_baseline"
            else:
                assigned_class = "small_model_skill_or_tool"
                class_basis = "rubric_triage"
        elif triage == "not_checkable":
            assigned_class = "not_checkable"
            class_basis = "rubric_triage"
        elif triage == "needs_larger_model":
            assigned_class = "needs_larger_model"
            class_basis = "rubric_triage"
        elif triage == "small_model_skill_or_tool":
            assigned_class = "small_model_skill_or_tool"
            class_basis = "rubric_triage"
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
                "baseline": baseline_rec,
                "p90_standards_family": p90_fam_ref,
                "notes": notes,
            }
        )

    outcomes_rows.sort(key=lambda r: (r["card_num"], r["outcome_idx"]))

    return {
        "schema_version": "1.0",
        "generated_date": "2026-11-28",
        "model_drafted_unreviewed": True,
        "disclaimer": (
            "Task candidates and rubric-triaged classes (small_model_skill_or_tool, needs_larger_model, not_checkable) "
            "are model-drafted and unreviewed hypotheses. Only no_llm_needed rows are backed by executed stdlib baseline "
            "scripts (n >= 30 synthetic instances, 0 failures). No LLM was run for this classification. The exhibit's "
            "'fit' field (automate/assist/both) is the exhibit author's label and is NOT used as ground truth."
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
    measured_rows = [r for r in outcomes if r.get("baseline") is not None]
    measured_failures = sum(int(r["baseline"]["failures"]) for r in measured_rows)
    distinct_scripts = data.get("baselines_measured", [])
    total_script_instances = sum(int(b["n"]) for b in distinct_scripts)
    total_script_failures = sum(int(b["failures"]) for b in distinct_scripts)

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

    # Card roll-up stats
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

    return {
        "total_cards": len(cards),
        "total_outcomes": len(outcomes),
        "class_counts": {cls: class_counts[cls] for cls in VALID_CLASSES},
        "checkable_count": checkable_count,
        "not_checkable_count": len(outcomes) - checkable_count,
        "not_checkable_reasons": dict(sorted(not_checkable_reasons.items())),
        "unmeasured_scriptable_count": unmeasured_scriptable_count,
        "measured_outcome_count": len(measured_rows),
        "measured_outcome_failures": measured_failures,
        "distinct_baseline_scripts": len(distinct_scripts),
        "total_script_instances": total_script_instances,
        "total_script_failures": total_script_failures,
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


def render_summary_tables_md(stats: dict[str, Any]) -> str:
    """Render reusable Markdown summary tables shared by SUMMARY.md and CRITIQUES.md."""
    cc = stats["class_counts"]
    n_out = stats["total_outcomes"]
    lines: list[str] = [
        "### Outcome Classification (Primary Unit: 600 Outcomes)",
        "",
        "| Class | Outcomes | Share | Basis |",
        "| --- | ---: | ---: | --- |",
        f"| `no_llm_needed` | {cc['no_llm_needed']} | {cc['no_llm_needed'] / n_out * 100:.1f}% | `measured_baseline` ({stats['distinct_baseline_scripts']} stdlib scripts, n=35 each, {stats['total_script_failures']} failures) |",
        f"| `small_model_skill_or_tool` | {cc['small_model_skill_or_tool']} | {cc['small_model_skill_or_tool'] / n_out * 100:.1f}% | `rubric_triage` (hypothesis; includes {stats['unmeasured_scriptable_count']} unmeasured scriptable candidates) |",
        f"| `needs_larger_model` | {cc['needs_larger_model']} | {cc['needs_larger_model'] / n_out * 100:.1f}% | `rubric_triage` (hypothesis; no larger model run) |",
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
    lines: list[str] = [
        "# Clairvoyance Artisan Cards — P90 Task Classification Summary",
        "",
        f"**Source:** {data['citation']} ([PROVENANCE.md](PROVENANCE.md)).",
        "",
        f"**Status:** {data['disclaimer']}",
        "",
        "**Primary unit of analysis:** The **outcome (600 outcomes across 200 role cards)**, because each card represents an occupational role rather than a single task.",
        "",
        render_summary_tables_md(stats),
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
            "### Measured Code-Only Baselines (`no_llm_needed`)",
            "",
            f"- **Outcomes backed by measured `code_only` baselines:** {stats['measured_outcome_count']} / {stats['total_outcomes']} (total failures: {stats['measured_outcome_failures']}).",
            f"- **Distinct stdlib baseline scripts run:** {stats['distinct_baseline_scripts']} scripts × 35 synthetic instances = {stats['total_script_instances']} total baseline trials ({stats['total_script_failures']} failures).",
            f"- **Unmeasured scriptable candidates:** {stats['unmeasured_scriptable_count']} outcomes (retained in `small_model_skill_or_tool` with `scriptable_candidate_unmeasured: true`, never labeled `no_llm_needed`).",
            "",
            "| Baseline Script | Outcomes | n | Failures | Seed | P90 Standards Family | SHA-256 (prefix) |",
            "| --- | ---: | ---: | ---: | ---: | --- | --- |",
        ]
    )
    by_bid = Counter(r["baseline"]["baseline_id"] for r in data["outcomes"] if r.get("baseline"))
    for b in data["baselines_measured"]:
        fam = f"`{b['p90_family_id']}`" if b.get("p90_family_id") else "—"
        lines.append(
            f"| `{b['script_path']}` | {by_bid[b['baseline_id']]} | {b['n']} | {b['failures']} | "
            f"`{b['instance_seed']}` | {fam} | `{b['sha256'][:12]}` |"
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
            "### Limitations",
            "",
            "1. **Roles are not tasks:** Each card is an occupational role summarized by three short descriptive phrases rather than formal task specifications.",
            "2. **Model-drafted and unreviewed candidates:** Every one-sentence `candidate_task` and every rubric-triaged label (`small_model_skill_or_tool`, `needs_larger_model`, `not_checkable`) is an unreviewed draft hypothesis.",
            "3. **No LLM runs performed:** Neither `<= 3B` nor larger-model evaluations were executed for this classification; only `no_llm_needed` outcomes are empirically measured (via synthetic `code_only` baselines).",
            "4. **Synthetic baselines test the formulated candidate, not real-world messiness:** Passing 35 synthetic instances proves the formulated task is scriptable, not that unstructured workplace inputs require no parsing.",
            "5. **Exhibit `fit` labels are not ground truth:** `automate` / `assist` / `both` reflect the exhibit author's assessment and are reported solely for comparison.",
            "6. **Lexical O*NET mapping:** Card-name-to-O*NET-SOC linking uses deterministic string/token matching (threshold 0.60) and is not a human-validated occupational crosswalk.",
            "",
        ]
    )
    return "\n".join(lines)


def validate_clairvoyance_artifacts(root: Path) -> list[str]:
    """Validate cards.json, outcomes-classified.json, baseline reruns, cards-classified.csv, and SUMMARY.md."""
    errors: list[str] = []
    cdir = clairvoyance_dir(root)
    cards_path = cdir / "cards.json"
    outcomes_path = cdir / "outcomes-classified.json"
    csv_path = cdir / "cards-classified.csv"
    summary_path = cdir / "SUMMARY.md"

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
    seen_pairs: set[tuple[int, int]] = set()
    for row in outcomes:
        pair = (int(row.get("card_num", -1)), int(row.get("outcome_idx", -1)))
        seen_pairs.add(pair)
        cls = row.get("class")
        basis = row.get("class_basis")
        if cls not in VALID_CLASSES:
            errors.append(f"Outcome {pair}: invalid class {cls!r}")
        if basis not in VALID_CLASS_BASES:
            errors.append(f"Outcome {pair}: invalid class_basis {basis!r}")
        if cls == "no_llm_needed":
            if basis != "measured_baseline":
                errors.append(f"Outcome {pair}: no_llm_needed must have class_basis='measured_baseline'")
            b = row.get("baseline")
            if not isinstance(b, dict):
                errors.append(f"Outcome {pair}: no_llm_needed missing baseline object")
            else:
                bid = b.get("baseline_id")
                if b.get("n", 0) < 30 or b.get("failures", 1) != 0:
                    errors.append(f"Outcome {pair}: baseline must have n>=30 and failures==0, got {b}")
                if bid not in live_baselines:
                    errors.append(f"Outcome {pair}: unknown baseline_id {bid!r}")
                else:
                    lb = live_baselines[bid]
                    if lb["sha256"] != b.get("sha256") or lb["failures"] != 0 or lb["n"] != b.get("n"):
                        errors.append(f"Outcome {pair}: live baseline rerun mismatch for {bid}")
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

    # Check CSV and SUMMARY.md sync
    expected_csv = render_cards_classified_csv(data, cards)
    if not csv_path.is_file() or csv_path.read_text(encoding="utf-8") != expected_csv:
        errors.append("docs/critiques/clairvoyance/cards-classified.csv is missing or out of sync")

    expected_summary = render_summary_md(data, cards)
    if not summary_path.is_file() or summary_path.read_text(encoding="utf-8") != expected_summary:
        errors.append("docs/critiques/clairvoyance/SUMMARY.md is missing or out of sync")

    return errors


def build_clairvoyance_artifacts(root: Path, onet_zip_path: Path = Path("/tmp/onet-31.0/db_31_0_text.zip")) -> dict[str, Any]:
    """Generate outcomes-classified.json, cards-classified.csv, and SUMMARY.md."""
    cdir = clairvoyance_dir(root)
    cards = json.loads((cdir / "cards.json").read_text(encoding="utf-8"))
    data = build_outcomes_classified(root, onet_zip_path=onet_zip_path)
    (cdir / "outcomes-classified.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (cdir / "cards-classified.csv").write_text(render_cards_classified_csv(data, cards), encoding="utf-8")
    (cdir / "SUMMARY.md").write_text(render_summary_md(data, cards), encoding="utf-8")
    return compute_clairvoyance_stats(data, cards)
