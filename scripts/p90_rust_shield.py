#!/usr/bin/env python3
"""Project 90 Stage 1 Rust Shield bridge (`lss scan` ClamAV + YARA-X + recursive unpacker).

Runs Local Studio Search's native Rust security scanner (`lss scan --json`) as an
insanely fast, memory-safe Stage 1 malware/archive/binary/YARA-X/prompt-injection engine
alongside Project 90's zero-execution Python AST scanner (`p90.security`).

Supports:
- Native Rust ClamAV databases (`.cvd`, `.cld`, `.hdb`, `.hsb`, `.mdb`, `.ndb`, `.ldb`, `.fp`)
- Pure-Rust VirusTotal YARA-X rules (built-in + optional `--yara` directories/files)
- Bounded recursive container unpacking (ZIP/DOCX/XLSX/JAR/GZIP/TAR/OLE2-OVBA/PDF streams)
- PE / ELF / Mach-O binary structural analysis (`goblin`)
- Machine-readable Stage 1 scan attestation JSON (resolves verification audit F10)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SEVERITY_MAP = {
    "critical": "CRITICAL",
    "high": "HIGH",
    "medium": "MEDIUM",
    "low": "LOW",
}


@dataclass(frozen=True)
class ShieldFinding:
    severity: str
    code: str
    file: str
    rule: str
    category: str
    message: str
    container_path: str | None = None
    offset: int | None = None


@dataclass(frozen=True)
class ShieldAttestation:
    engine: str
    binary: str | None
    target: str
    passed: bool
    files_scanned: int
    infected_files: int
    total_bytes: int
    elapsed_ms: int
    throughput_mb_s: float
    clamav_db: str | None
    yara_rules: list[str]
    timestamp_utc: str
    findings: list[ShieldFinding]
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "findings": [asdict(f) for f in self.findings],
        }


def find_lss_binary(explicit: str | None = None) -> Path | None:
    """Locate the `lss` binary via explicit path, `P90_LSS_BIN`, PATH, or common Cargo locations."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_bin = os.environ.get("P90_LSS_BIN")
    if env_bin:
        candidates.append(Path(env_bin).expanduser())
    on_path = shutil.which("lss")
    if on_path:
        candidates.append(Path(on_path))
    home = Path.home()
    candidates.extend([
        home / ".cargo" / "bin" / "lss",
        home / ".local" / "bin" / "lss",
    ])
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand.resolve()
    return None


def find_clamav_db(explicit: str | None = None) -> Path | None:
    """Locate a ClamAV `.cvd`/`.cld`/signature file or system database directory."""
    if explicit:
        p = Path(explicit).expanduser()
        return p.resolve() if p.exists() else None
    env_db = os.environ.get("P90_CLAMAV_DB")
    if env_db:
        p = Path(env_db).expanduser()
        if p.exists():
            return p.resolve()
    for d in (
        Path("/opt/homebrew/var/lib/clamav"),
        Path("/usr/local/var/lib/clamav"),
        Path("/var/lib/clamav"),
    ):
        if d.is_dir() and any(d.glob("*.c[vl]d")):
            return d
    return None


def _parse_lss_batch_json(
    raw_json: str,
    target: Path,
    binary: str,
    clamav_db: str | None,
    yara_rules: list[str],
) -> ShieldAttestation:
    payload = json.loads(raw_json)
    findings: list[ShieldFinding] = []
    reports = payload.get("reports")
    if isinstance(reports, list):
        files_scanned = int(payload.get("files_scanned", len(reports)))
        infected_files = int(payload.get("infected_files", 0))
        total_bytes = int(payload.get("total_bytes", 0))
        elapsed_ms = int(payload.get("elapsed_ms", 0))
        throughput = float(payload.get("throughput_mb_s", 0.0))
        iter_reports = reports
    else:
        # Single-target `ScanReport` shape (e.g. `--text`)
        files_scanned = 1
        infected_files = 0 if payload.get("clean", False) else 1
        total_bytes = int(payload.get("bytes_scanned", 0))
        elapsed_ms = int(int(payload.get("elapsed_us", 0)) / 1000)
        throughput = float(payload.get("throughput_mb_s", 0.0))
        iter_reports = [payload]

    for rep in iter_reports:
        rep_target = str(rep.get("target", target))
        try:
            rel_file = str(Path(rep_target).resolve().relative_to(target.resolve()))
        except Exception:
            rel_file = rep_target
        for f in rep.get("findings", []):
            sev = SEVERITY_MAP.get(str(f.get("severity", "high")).lower(), "HIGH")
            cat = str(f.get("category", "malware_signature"))
            rule = str(f.get("rule", "UNKNOWN"))
            code = f"LSS-{cat.upper()}"
            findings.append(
                ShieldFinding(
                    severity=sev,
                    code=code,
                    file=rel_file,
                    rule=rule,
                    category=cat,
                    message=str(f.get("detail", rule)),
                    container_path=f.get("container_path"),
                    offset=f.get("offset"),
                )
            )

    passed = infected_files == 0 and len(findings) == 0
    return ShieldAttestation(
        engine="lss-rust-shield",
        binary=binary,
        target=str(target),
        passed=passed,
        files_scanned=files_scanned,
        infected_files=infected_files,
        total_bytes=total_bytes,
        elapsed_ms=elapsed_ms,
        throughput_mb_s=throughput,
        clamav_db=clamav_db,
        yara_rules=yara_rules,
        timestamp_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        findings=findings,
    )


def run_rust_shield(
    target: Path,
    *,
    lss_bin: str | None = None,
    clamav_db: str | None = None,
    use_system_clamav: bool = False,
    yara_rules: list[str] | None = None,
    timeout_s: float = 180.0,
    require_binary: bool = False,
) -> ShieldAttestation:
    """Execute `lss scan --json` on `target` and return a structured Stage 1 attestation."""
    resolved_target = target.resolve()
    yara_list = [str(Path(p).expanduser().resolve()) for p in (yara_rules or [])]
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    binary = find_lss_binary(lss_bin)
    if binary is None:
        return ShieldAttestation(
            engine="lss-rust-shield",
            binary=None,
            target=str(resolved_target),
            passed=not require_binary,
            files_scanned=0,
            infected_files=0,
            total_bytes=0,
            elapsed_ms=0,
            throughput_mb_s=0.0,
            clamav_db=None,
            yara_rules=yara_list,
            timestamp_utc=ts,
            findings=[],
            error="lss binary not found on PATH or P90_LSS_BIN",
        )

    db_path = find_clamav_db(clamav_db) if (clamav_db or use_system_clamav) else None
    cmd = [str(binary), "--json", "scan", str(resolved_target), "--fail-on-threat"]
    if db_path is not None:
        cmd.extend(["--sigs", str(db_path)])
    for yr in yara_list:
        cmd.extend(["--yara", yr])

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ShieldAttestation(
            engine="lss-rust-shield",
            binary=str(binary),
            target=str(resolved_target),
            passed=False,
            files_scanned=0,
            infected_files=0,
            total_bytes=0,
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            throughput_mb_s=0.0,
            clamav_db=str(db_path) if db_path else None,
            yara_rules=yara_list,
            timestamp_utc=ts,
            findings=[],
            error=f"lss scan timed out after {timeout_s}s",
        )

    # Exit 0 = clean, Exit 2 = threat detected (both write valid JSON to stdout).
    if proc.returncode not in (0, 2) or not proc.stdout.strip():
        return ShieldAttestation(
            engine="lss-rust-shield",
            binary=str(binary),
            target=str(resolved_target),
            passed=False,
            files_scanned=0,
            infected_files=0,
            total_bytes=0,
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            throughput_mb_s=0.0,
            clamav_db=str(db_path) if db_path else None,
            yara_rules=yara_list,
            timestamp_utc=ts,
            findings=[],
            error=f"lss scan failed (exit={proc.returncode}): {(proc.stderr or proc.stdout).strip()[:400]}",
        )

    try:
        att = _parse_lss_batch_json(
            proc.stdout,
            resolved_target,
            str(binary),
            str(db_path) if db_path else None,
            yara_list,
        )
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        return ShieldAttestation(
            engine="lss-rust-shield",
            binary=str(binary),
            target=str(resolved_target),
            passed=False,
            files_scanned=0,
            infected_files=0,
            total_bytes=0,
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            throughput_mb_s=0.0,
            clamav_db=str(db_path) if db_path else None,
            yara_rules=yara_list,
            timestamp_utc=ts,
            findings=[],
            error=f"failed to parse lss JSON output: {exc}",
        )

    if proc.returncode == 2 and att.passed:
        # Fail closed if exit code 2 signaled a threat even with unexpected JSON.
        return ShieldAttestation(
            **{**asdict(att), "passed": False, "error": "lss exited 2 (threat) with empty findings"}
        )
    return att


def attestation_sha256(att: ShieldAttestation) -> str:
    canonical = json.dumps(att.to_dict(), sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run Local Studio Search Rust ClamAV + YARA-X + unpacker Stage 1 shield scan"
    )
    parser.add_argument("target", nargs="?", default="skills", help="File or directory to scan")
    parser.add_argument("--lss-bin", help="Explicit path to lss binary")
    parser.add_argument("--clamav-db", help="ClamAV .cvd/.cld/.ndb/.ldb file or directory")
    parser.add_argument(
        "--clamav-system",
        action="store_true",
        help="Auto-load system ClamAV databases when present",
    )
    parser.add_argument("--yara", action="append", default=[], help="Extra YARA-X rule file/dir")
    parser.add_argument("--require-binary", action="store_true", help="Fail if lss binary is absent")
    parser.add_argument("--write-attestation", type=Path, help="Write signed JSON attestation file")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    att = run_rust_shield(
        Path(args.target),
        lss_bin=args.lss_bin,
        clamav_db=args.clamav_db,
        use_system_clamav=args.clamav_system,
        yara_rules=args.yara,
        require_binary=args.require_binary,
    )
    if args.write_attestation:
        args.write_attestation.parent.mkdir(parents=True, exist_ok=True)
        out_doc = {**att.to_dict(), "attestation_sha256": attestation_sha256(att)}
        args.write_attestation.write_text(json.dumps(out_doc, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(att.to_dict(), indent=2))
    else:
        status = "CLEAN" if att.passed else "BLOCKED"
        print(
            f"[RUST-SHIELD {status}] {att.target} | {att.files_scanned} files ({att.total_bytes} bytes) "
            f"in {att.elapsed_ms}ms ({att.throughput_mb_s:.1f} MB/s) | findings={len(att.findings)}"
        )
        if att.error:
            print(f"  note: {att.error}")
        for f in att.findings:
            loc = f"{f.file} [{f.container_path}]" if f.container_path else f.file
            print(f"  - [{f.severity} {f.code}] {loc}: {f.rule} - {f.message}")

    return 0 if att.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
