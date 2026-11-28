#!/usr/bin/env python3
"""Standardized provenance capture for Project 90 inference benchmarks and eval runs."""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _run_out(cmd: list[str], env: dict[str, str] | None = None, timeout: int = 15) -> str:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
        return (proc.stdout or proc.stderr or "").strip()
    except Exception as exc:
        return f"<error: {exc}>"


def sha256_file(path: str | Path) -> str:
    p = Path(path)
    if not p.is_file():
        return ""
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git_info(repo_dir: str | Path | None = None) -> dict[str, Any]:
    cwd = str(repo_dir) if repo_dir else "."
    sha = _run_out(["git", "-C", cwd, "rev-parse", "HEAD"])
    short = _run_out(["git", "-C", cwd, "rev-parse", "--short", "HEAD"])
    status = _run_out(["git", "-C", cwd, "status", "--porcelain"])
    return {
        "project90_git_sha": sha,
        "project90_git_short": short,
        "project90_dirty": bool(status),
    }


def gpu_info(gpu_index: int | None = None) -> dict[str, Any]:
    raw = _run_out([
        "nvidia-smi",
        "--query-gpu=index,name,driver_version,memory.total,memory.used",
        "--format=csv,noheader",
    ])
    smi_head = _run_out(["nvidia-smi"])
    m_cuda = re.search(r"CUDA Version:\s*([0-9.]+)", smi_head)
    cuda_ver = m_cuda.group(1) if m_cuda else "unknown"
    gpus: list[dict[str, Any]] = []
    for line in raw.splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) >= 5:
            gpus.append({
                "index": int(parts[0]),
                "name": parts[1],
                "driver_version": parts[2],
                "memory_total": parts[3],
                "memory_used": parts[4],
            })
    selected = None
    if gpu_index is not None:
        for g in gpus:
            if g["index"] == gpu_index:
                selected = g
                break
    return {
        "cuda_version": cuda_ver,
        "nvidia_driver": gpus[0]["driver_version"] if gpus else "unknown",
        "selected_gpu": selected,
        "all_gpus": gpus,
    }


def llama_cpp_version(llama_dir: str | Path) -> str:
    ldir = Path(llama_dir)
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = f"{ldir}:{env.get('LD_LIBRARY_PATH', '')}".rstrip(":")
    return _run_out([str(ldir / "llama-server"), "--version"], env=env)


def collect_provenance(
    *,
    repo_dir: str | Path = ".",
    llama_dir: str | Path | None = None,
    gguf_path: str | Path | None = None,
    gguf_sha256: str | None = None,
    gpu_index: int | None = None,
    argv: list[str] | None = None,
    server_flags: dict[str, Any] | None = None,
    seed: int | None = None,
    thinking_off: bool | None = None,
) -> dict[str, Any]:
    prov: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **git_info(repo_dir),
        **gpu_info(gpu_index),
        "llama_cpp_version": llama_cpp_version(llama_dir) if llama_dir else None,
        "gguf_path": str(gguf_path) if gguf_path else None,
        "gguf_sha256": gguf_sha256 if gguf_sha256 is not None else (sha256_file(gguf_path) if gguf_path else None),
        "argv": argv,
        "server_flags": server_flags or {},
        "seed": seed,
        "thinking_off": thinking_off,
    }
    return prov
