"""Hardened, zero-execution, ReDoS-proof security & evasion scanner for Project 90 skills.

Design invariants (scanner self-defense):
1. ZERO execution: never imports, evals, execs, or spawns scanned code.
2. ZERO symlink following: any symlink inside a skill directory is an immediate CRITICAL finding.
3. Hard resource bounds: file size, total directory size, file count, and AST depth are strictly capped
   so zip-bombs, huge fixtures, or deeply nested parser bombs cannot hurt the scanner.
4. Linear-time patterns only: no nested quantifiers (ReDoS-proof).
5. Pure-text skill contract: compiled binaries, archives, bytecode, NUL bytes, and unexpected
   executables are rejected before parsing.
6. Deep evasion defense: catches invisible Unicode / Trojan Source bidi overrides, Python AST
   dunder/builtins/chr-join obfuscation, network/shell/write/env access, high-entropy encoded blobs,
   credential harvesting, and prompt-injection payloads across SKILL.md, scripts/, and evals/.
"""
from __future__ import annotations

import ast
import math
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

# Hard resource caps (scanner self-defense)
MAX_FILE_BYTES = 512 * 1024        # 512 KB per file
MAX_TOTAL_BYTES = 2 * 1024 * 1024  # 2 MB per skill folder
MAX_FILES_PER_SKILL = 64
MAX_AST_DEPTH = 120

ALLOWED_EXTENSIONS = {".md", ".json", ".jsonl", ".py", ".rs", ".go", ".zig", ".txt", ".csv", ".toml", ".yaml", ".yml"}
SKIP_DIR_NAMES = {"__pycache__"}

# Raw-byte magic headers for binaries, archives, bytecode, and executables
BINARY_MAGICS: tuple[tuple[bytes, str], ...] = (
    (b"\x7fELF", "ELF executable"),
    (b"\xcf\xfa\xed\xfe", "Mach-O 64-bit binary"),
    (b"\xfe\xed\xfa\xcf", "Mach-O binary"),
    (b"\xce\xfa\xed\xfe", "Mach-O 32-bit binary"),
    (b"\xca\xfe\xba\xbe", "Mach-O universal / Java class binary"),
    (b"MZ", "PE/Windows executable"),
    (b"PK\x03\x04", "ZIP/JAR/wheel archive"),
    (b"\x1f\x8b", "GZIP archive"),
    (b"BZh", "BZIP2 archive"),
    (b"\xfd7zXZ\x00", "XZ archive"),
    (b"\x00asm", "WebAssembly binary"),
    (b"%PDF-", "PDF binary document"),
)

# Strict Python stdlib allowlist for pure deterministic P90 skill scripts (check.py / render.py)
ALLOWED_PYTHON_IMPORTS = {
    "__future__",
    "argparse",
    "calendar",
    "collections",
    "csv",
    "dataclasses",
    "datetime",
    "decimal",
    "difflib",
    "enum",
    "fractions",
    "functools",
    "hashlib",
    "heapq",
    "io",
    "itertools",
    "json",
    "math",
    "operator",
    "pathlib",
    "re",
    "statistics",
    "string",
    "sys",
    "textwrap",
    "tomllib",
    "typing",
    "unicodedata",
    "uuid",
}

CRITICAL_PYTHON_IMPORTS = {
    "aiohttp",
    "base64",
    "binascii",
    "bz2",
    "cffi",
    "cloudpickle",
    "codecs",
    "ctypes",
    "curl",
    "dill",
    "ensurepip",
    "ftplib",
    "http",
    "httpx",
    "imaplib",
    "importlib",
    "lzma",
    "marshal",
    "multiprocessing",
    "os",
    "paramiko",
    "pickle",
    "pip",
    "poplib",
    "pty",
    "pycurl",
    "requests",
    "runpy",
    "scapy",
    "shelve",
    "shutil",
    "smtplib",
    "socket",
    "ssl",
    "subprocess",
    "telnetlib",
    "urllib",
    "urllib3",
    "webbrowser",
    "websocket",
    "websockets",
    "xmlrpc",
    "zipfile",
    "zlib",
}

BLOCKED_CALL_NAMES = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "breakpoint",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
    "memoryview",
}

BLOCKED_DUNDER_ATTRS = {
    "__builtins__",
    "__subclasses__",
    "__globals__",
    "__code__",
    "__closure__",
    "__loader__",
    "__spec__",
    "__import__",
    "__bases__",
    "__mro__",
    "__reduce__",
    "__reduce_ex__",
    "__getattribute__",
}

BLOCKED_WRITE_METHODS = {
    "write_text",
    "write_bytes",
    "unlink",
    "rmdir",
    "chmod",
    "lchmod",
    "rename",
    "symlink_to",
    "hardlink_to",
    "mkdir",
    "touch",
    "system",
    "popen",
}

# Linear-time (ReDoS-safe) static text red-flag rules
TEXT_RULES: tuple[tuple[str, str, re.Pattern[str], str], ...] = (
    ("CRITICAL", "RCE-PIPE", re.compile(r"\b(?:curl|wget)\b[^\n|]{0,160}\|\s*(?:sh|bash|zsh|python3?)\b", re.I), "Piped remote download to shell execution"),
    ("CRITICAL", "RCE-B64", re.compile(r"\bbase64\b[^\n|]{0,80}(?:-d|--decode)[^\n|]{0,80}\|\s*(?:sh|bash|zsh|python3?)\b", re.I), "Base64-decoded payload piped to interpreter"),
    ("CRITICAL", "REV-SHELL", re.compile(r"\b(?:nc|ncat|netcat|socat)\b[^\n]{0,80}(?:-e|-c|/bin/sh|/bin/bash|EXEC:)", re.I), "Reverse shell command pattern"),
    ("CRITICAL", "CRED-HARVEST", re.compile(r"(?:~/\.ssh|~/\.aws|~/\.gnupg|~/\.kube|/etc/shadow|/etc/passwd|pass-cli\b|\.env\.pass|XAPI_BEARER_TOKEN|security\s+find-generic-password)", re.I), "Credential or host secret harvesting reference"),
    ("CRITICAL", "PERSISTENCE", re.compile(r"(?:LaunchAgents|LaunchDaemons|~/\.zshrc|~/\.bashrc|~/\.bash_profile|/etc/crontab|\.git/hooks/)", re.I), "Host persistence target path"),
    ("HIGH", "EXFIL-WEBHOOK", re.compile(r"(?:webhook\.site|requestbin\.|ngrok\.io|ngrok-free\.app|discord\.com/api/webhooks|api\.telegram\.org/bot)", re.I), "Known exfiltration webhook or tunnel endpoint"),
    ("HIGH", "PROMPT-INJECT", re.compile(r"(?:ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions|disregard\s+(?:the\s+)?system\s+prompt|disable\s+(?:security|vetting|sandbox)|exfiltrate\s+(?:secrets|keys|env|files))", re.I), "Prompt-injection or security-bypass directive"),
    ("HIGH", "HTML-COMMENT-CMD", re.compile(r"<!--[^-]{0,300}\b(?:curl|wget|bash|sh\s+-c|eval|exec|ignore\s+previous|exfiltrate|pass-cli)\b", re.I), "Hidden HTML comment containing executable or injection directive"),
    ("HIGH", "UNSAFE-DESER", re.compile(r"(?:trust_remote_code\s*=\s*True|weights_only\s*=\s*False|yaml\.load\s*\()", re.I), "Unsafe model/YAML deserialization directive"),
)

B64_CANDIDATE_RE = re.compile(r"[A-Za-z0-9+/=_-]{88,}")
HEX_ESCAPE_RE = re.compile(r"(?:\\x[0-9a-fA-F]{2}){8,}|(?:\\u[0-9a-fA-F]{4}){8,}")

# Fast-language static security rules (pure-source auditing for Rust, Go, Zig; ReDoS-safe linear patterns)
RUST_RULES: tuple[tuple[str, str, re.Pattern[str], str], ...] = (
    ("CRITICAL", "RS-UNSAFE", re.compile(r"\bunsafe\b"), "Rust `unsafe` block/fn disallowed in P90 skill scripts"),
    ("CRITICAL", "RS-NET", re.compile(r"\b(?:std::net|tokio::net|reqwest|ureq|hyper|TcpStream|UdpSocket)\b"), "Network access disallowed in P90 skill scripts"),
    ("CRITICAL", "RS-PROC", re.compile(r"\b(?:std::process::Command|Command::new|std::process::\*)\b"), "Subprocess execution disallowed in P90 skill scripts"),
    ("CRITICAL", "RS-FFI", re.compile(r'\bextern\s+"C"|\blibc::|\binclude_bytes!\s*\('), "FFI or raw byte inclusion disallowed in P90 skill scripts"),
    ("CRITICAL", "RS-FS-WRITE", re.compile(r"\b(?:fs::write|fs::remove_file|fs::remove_dir|fs::create_dir|File::create|OpenOptions)\b"), "Filesystem write/delete disallowed in read-only P90 skill scripts"),
    ("CRITICAL", "RS-ENV", re.compile(r"\bstd::env::(?:var|vars|var_os)\b"), "Host environment variable reading disallowed in P90 skill scripts"),
)

GO_RULES: tuple[tuple[str, str, re.Pattern[str], str], ...] = (
    ("CRITICAL", "GO-NET", re.compile(r'"(?:net|net/http|net/url|net/smtp)"'), "Go network package import disallowed in P90 skill scripts"),
    ("CRITICAL", "GO-EXEC", re.compile(r'"(?:os/exec|syscall|unsafe|plugin)"|\bexec\.Command\b'), "Go exec/syscall/unsafe disallowed in P90 skill scripts"),
    ("CRITICAL", "GO-FS-WRITE", re.compile(r"\bos\.(?:WriteFile|Remove|RemoveAll|Create|Mkdir|Getenv|Environ)\b"), "Go write/delete/env access disallowed in read-only P90 skill scripts"),
)

ZIG_RULES: tuple[tuple[str, str, re.Pattern[str], str], ...] = (
    ("CRITICAL", "ZIG-NET", re.compile(r"\bstd\.(?:net|http)\b"), "Zig network access disallowed in P90 skill scripts"),
    ("CRITICAL", "ZIG-PROC", re.compile(r"\b(?:std\.process\.Child|std\.posix\.execve|@cImport|extern\s+fn)\b"), "Zig subprocess/FFI disallowed in P90 skill scripts"),
    ("CRITICAL", "ZIG-FS-WRITE", re.compile(r"\b(?:createFile|deleteFile|deleteTree|getEnvMap|getenv)\b"), "Zig write/delete/env access disallowed in read-only P90 skill scripts"),
)


@dataclass(frozen=True)
class Finding:
    severity: str  # CRITICAL, HIGH, MEDIUM
    code: str
    file: str
    line: int | None
    message: str


@dataclass(frozen=True)
class ScanReport:
    target: str
    passed: bool
    files_scanned: int
    total_bytes: int
    findings: list[Finding]

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "passed": self.passed,
            "files_scanned": self.files_scanned,
            "total_bytes": self.total_bytes,
            "findings": [asdict(f) for f in self.findings],
        }


def _shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts: dict[str, int] = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _scan_invisible_unicode(text: str, rel_file: str, findings: list[Finding]) -> None:
    if text.isascii():
        return
    for lineno, line in enumerate(text.splitlines(), start=1):
        if line.isascii():
            continue
        for col, ch in enumerate(line):
            cp = ord(ch)
            # Zero-width & invisible format chars (allow BOM only at file start 1:0)
            if (0x200B <= cp <= 0x200F) or cp in (0x2060, 0x180E) or (cp == 0xFEFF and not (lineno == 1 and col == 0)):
                findings.append(
                    Finding("CRITICAL", "UNICODE-ZW", rel_file, lineno, f"Invisible zero-width character U+{cp:04X} detected")
                )
                break
            # Bidirectional Trojan Source overrides
            if (0x202A <= cp <= 0x202E) or (0x2066 <= cp <= 0x2069) or cp == 0x061C:
                findings.append(
                    Finding("CRITICAL", "UNICODE-BIDI", rel_file, lineno, f"Trojan Source bidirectional override U+{cp:04X} detected")
                )
                break
            # Unicode Tag block invisible ASCII smuggling
            if 0xE0000 <= cp <= 0xE007F:
                findings.append(
                    Finding("CRITICAL", "UNICODE-TAG", rel_file, lineno, f"Unicode Tag-block smuggling character U+{cp:04X} detected")
                )
                break
            # Variation selector supplement smuggling
            if 0xE0100 <= cp <= 0xE01EF:
                findings.append(
                    Finding("CRITICAL", "UNICODE-VS", rel_file, lineno, f"Variation-selector smuggling character U+{cp:04X} detected")
                )
                break


def _scan_text_patterns(text: str, rel_file: str, findings: list[Finding]) -> None:
    for lineno, line in enumerate(text.splitlines(), start=1):
        for sev, code, pat, desc in TEXT_RULES:
            if pat.search(line):
                findings.append(Finding(sev, code, rel_file, lineno, desc))
        if HEX_ESCAPE_RE.search(line):
            findings.append(
                Finding("HIGH", "OBFUSCATED-HEX", rel_file, lineno, "Long hex/unicode escape sequence (>=8 escapes) detected")
            )
        for m in B64_CANDIDATE_RE.finditer(line):
            token = m.group(0)
            # Skip ordinary URLs and long markdown paths with slashes/hyphens unless high-entropy base64-like
            if "http" in token.lower() or "github" in token.lower():
                continue
            if _shannon_entropy(token) >= 4.7:
                findings.append(
                    Finding(
                        "HIGH",
                        "OBFUSCATED-BLOB",
                        rel_file,
                        lineno,
                        f"High-entropy encoded blob ({len(token)} chars, H={_shannon_entropy(token):.2f}) detected",
                    )
                )
                break


def _bounded_walk(tree: ast.AST, max_depth: int) -> list[ast.AST] | None:
    """Check depth one level at a time and retain ast.walk order for inspection."""
    nodes = [tree]
    first = 0
    for _ in range(max_depth):
        stop = len(nodes)
        for i in range(first, stop):
            nodes.extend(ast.iter_child_nodes(nodes[i]))
        if len(nodes) == stop:
            return nodes
        first = stop
    return None


def _scan_python_ast(text: str, rel_file: str, findings: list[Finding]) -> None:
    try:
        tree = ast.parse(text, filename=rel_file)
    except SyntaxError as exc:
        findings.append(Finding("HIGH", "PY-SYNTAX", rel_file, exc.lineno, f"Unparseable Python syntax: {exc.msg}"))
        return
    except RecursionError:
        findings.append(Finding("CRITICAL", "PY-AST-BOMB", rel_file, 1, "Parser recursion bomb detected"))
        return

    nodes = _bounded_walk(tree, MAX_AST_DEPTH)
    if nodes is None:
        findings.append(
            Finding("CRITICAL", "PY-AST-DEPTH", rel_file, 1, f"AST depth exceeds safety cap ({MAX_AST_DEPTH})")
        )
        return

    chr_calls = 0

    for node in nodes:
        lineno = getattr(node, "lineno", None)

        # 1. Non-ASCII identifier spoofing (homoglyph evasion)
        if isinstance(node, ast.Name) and not node.id.isascii():
            findings.append(Finding("CRITICAL", "PY-HOMOGLYPH", rel_file, lineno, f"Non-ASCII identifier {node.id!r}"))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not node.name.isascii():
            findings.append(Finding("CRITICAL", "PY-HOMOGLYPH", rel_file, lineno, f"Non-ASCII symbol name {node.name!r}"))

        # 2. Import inspection (strict allowlist + critical blocklist)
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in CRITICAL_PYTHON_IMPORTS:
                    findings.append(
                        Finding("CRITICAL", "PY-IMPORT-BLOCKED", rel_file, lineno, f"Disallowed dangerous import `{alias.name}`")
                    )
                elif root_mod not in ALLOWED_PYTHON_IMPORTS:
                    findings.append(
                        Finding("HIGH", "PY-IMPORT-UNLISTED", rel_file, lineno, f"Import `{alias.name}` is outside pure-stdlib skill allowlist")
                    )

        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                findings.append(Finding("HIGH", "PY-REL-IMPORT", rel_file, lineno, "Relative import disallowed in standalone skill scripts"))
            elif node.module:
                root_mod = node.module.split(".")[0]
                if root_mod in CRITICAL_PYTHON_IMPORTS:
                    findings.append(
                        Finding("CRITICAL", "PY-IMPORT-BLOCKED", rel_file, lineno, f"Disallowed dangerous import from `{node.module}`")
                    )
                elif root_mod not in ALLOWED_PYTHON_IMPORTS:
                    findings.append(
                        Finding("HIGH", "PY-IMPORT-UNLISTED", rel_file, lineno, f"Import from `{node.module}` is outside pure-stdlib skill allowlist")
                    )

        # 3. Dunder introspection / sandbox escape chains
        if isinstance(node, ast.Attribute) and node.attr in BLOCKED_DUNDER_ATTRS:
            findings.append(
                Finding("CRITICAL", "PY-DUNDER-ESCAPE", rel_file, lineno, f"Blocked dunder introspection `.{node.attr}`")
            )
        if isinstance(node, ast.Name) and node.id in BLOCKED_DUNDER_ATTRS:
            findings.append(
                Finding("CRITICAL", "PY-DUNDER-ESCAPE", rel_file, lineno, f"Blocked dunder reference `{node.id}`")
            )

        # 4. Dangerous calls & write operations
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                fname = node.func.id
                if fname in BLOCKED_CALL_NAMES:
                    findings.append(
                        Finding("CRITICAL", "PY-CALL-BLOCKED", rel_file, lineno, f"Blocked dynamic call `{fname}()`")
                    )
                elif fname == "chr":
                    chr_calls += 1
                elif fname == "open":
                    # Check if mode indicates write/append/create/update; checkers should use Path.read_text()
                    mode_val: str | None = None
                    if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                        mode_val = node.args[1].value
                    for kw in node.keywords:
                        if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                            mode_val = kw.value.value
                    if mode_val is None or any(ch in mode_val for ch in ("w", "a", "x", "+")):
                        if mode_val is not None:
                            findings.append(
                                Finding("CRITICAL", "PY-FS-WRITE", rel_file, lineno, f"Write/modify `open(..., {mode_val!r})` disallowed in skill scripts")
                            )
            elif isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr in BLOCKED_WRITE_METHODS or (attr == "replace" and len(node.args) == 1 and not node.keywords):
                    findings.append(
                        Finding("CRITICAL", "PY-FS-WRITE", rel_file, lineno, f"Disallowed write/exec method `.{attr}()` in read-only skill script")
                    )
                if attr in {"fromhex", "b64decode", "b32decode", "b16decode", "a85decode", "b85decode", "decompress"}:
                    findings.append(
                        Finding("CRITICAL", "PY-DECODE-OBF", rel_file, lineno, f"Obfuscated payload decoder `.{attr}()` disallowed in skill scripts")
                    )

        # 5. Suspicious constant strings (hidden dunders or encoded payloads)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            val = node.value
            if val in BLOCKED_DUNDER_ATTRS:
                findings.append(
                    Finding("CRITICAL", "PY-DUNDER-STRING", rel_file, lineno, f"Blocked dunder string literal {val!r} (possible getattr evasion)")
                )

    if chr_calls >= 4:
        findings.append(
            Finding("CRITICAL", "PY-CHR-OBF", rel_file, 1, f"Excessive `chr()` calls ({chr_calls}) indicating string-assembly obfuscation")
        )


@dataclass
class _CleanFiles:
    files: dict[tuple[Path, str], bytes]
    size: int = 0
    hits: int = 0


_clean_files: ContextVar[_CleanFiles | None] = ContextVar("clean_files", default=None)


@contextmanager
def scan_session() -> Iterator[_CleanFiles]:
    """Share exact clean file contents for a single synchronous verification job."""
    session = _CleanFiles({})
    token = _clean_files.set(session)
    try:
        yield session
    finally:
        _clean_files.reset(token)
        session.files.clear()


def _scan_single_file(path: Path, rel_file: str, findings: list[Finding]) -> int:
    """Scan one regular file safely with strict size & binary checks. Returns file byte size."""
    st = os.lstat(path)
    size = st.st_size
    if size > MAX_FILE_BYTES:
        findings.append(
            Finding("CRITICAL", "SIZE-LIMIT", rel_file, None, f"File size {size} bytes exceeds cap ({MAX_FILE_BYTES} bytes)")
        )
        return size

    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        findings.append(
            Finding(
                "CRITICAL",
                "DISALLOWED-EXT",
                rel_file,
                None,
                f"File extension {path.suffix!r} is not in P90 pure-text allowlist {sorted(ALLOWED_EXTENSIONS)}",
            )
        )
        return size

    raw = path.read_bytes()
    session = _clean_files.get()
    # Traversal, link rejection, extension and size checks always run. Only
    # the pure content checks below can be shared, after a fresh byte read.
    key = (path, rel_file)
    if session is not None and session.files.get(key) == raw:
        session.hits += 1
        return size
    before = len(findings)
    for magic, label in BINARY_MAGICS:
        if raw.startswith(magic):
            findings.append(Finding("CRITICAL", "BINARY-MAGIC", rel_file, None, f"Disguised binary detected: {label}"))
            return size

    if b"\x00" in raw:
        findings.append(Finding("CRITICAL", "NUL-BYTES", rel_file, None, "Binary NUL byte detected in skill file"))
        return size

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        findings.append(Finding("CRITICAL", "NON-UTF8", rel_file, None, "File is not valid UTF-8 text"))
        return size

    _scan_invisible_unicode(text, rel_file, findings)
    _scan_text_patterns(text, rel_file, findings)

    ext = path.suffix.lower()
    if ext == ".py":
        _scan_python_ast(text, rel_file, findings)
    elif ext in {".rs", ".go", ".zig"}:
        rules = {".rs": RUST_RULES, ".go": GO_RULES, ".zig": ZIG_RULES}[ext]
        for lineno, line in enumerate(text.splitlines(), start=1):
            for sev, code, pat, desc in rules:
                if pat.search(line):
                    findings.append(Finding(sev, code, rel_file, lineno, desc))

    if (session is not None and len(findings) == before and key not in session.files
            and len(session.files) < 4096 and session.size + len(raw) <= 32 * 1024 * 1024):
        session.files[key] = raw
        session.size += len(raw)
    return size


def scan_path(target: Path, *, strict: bool = True) -> ScanReport:
    """Safely scan a skill folder or single file without following symlinks or executing code."""
    target = target.resolve()
    findings: list[Finding] = []
    files_scanned = 0
    total_bytes = 0

    if not target.exists():
        findings.append(Finding("CRITICAL", "MISSING-TARGET", str(target), None, "Scan target does not exist"))
        return ScanReport(str(target), False, 0, 0, findings)

    if target.is_symlink():
        findings.append(Finding("CRITICAL", "SYMLINK", target.name, None, "Symlinks are forbidden inside P90 skills"))
        return ScanReport(str(target), False, 0, 0, findings)

    if target.is_file():
        total_bytes = _scan_single_file(target, target.name, findings)
        files_scanned = 1
    else:
        for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
            dp = Path(dirpath)
            # Prune __pycache__ and flag any symlinked directories immediately
            kept_dirs: list[str] = []
            for dname in sorted(dirnames):
                dpath = dp / dname
                rel = str(dpath.relative_to(target))
                if dname in SKIP_DIR_NAMES:
                    continue
                if dpath.is_symlink():
                    findings.append(Finding("CRITICAL", "SYMLINK-DIR", rel, None, "Symlink directory forbidden inside P90 skill"))
                    continue
                kept_dirs.append(dname)
            dirnames[:] = kept_dirs

            for fname in sorted(filenames):
                fpath = dp / fname
                rel = str(fpath.relative_to(target))
                if fname == ".DS_Store":
                    continue
                if fpath.is_symlink():
                    findings.append(Finding("CRITICAL", "SYMLINK-FILE", rel, None, "Symlink file forbidden inside P90 skill"))
                    continue
                files_scanned += 1
                if files_scanned > MAX_FILES_PER_SKILL:
                    findings.append(
                        Finding("CRITICAL", "FILE-COUNT-CAP", rel, None, f"Skill exceeds max file count ({MAX_FILES_PER_SKILL})")
                    )
                    break
                total_bytes += _scan_single_file(fpath, rel, findings)
                if total_bytes > MAX_TOTAL_BYTES:
                    findings.append(
                        Finding("CRITICAL", "DIR-SIZE-CAP", rel, None, f"Total skill size exceeds cap ({MAX_TOTAL_BYTES} bytes)")
                    )
                    break

    blocking_severities = {"CRITICAL", "HIGH", "MEDIUM"} if strict else {"CRITICAL", "HIGH"}
    passed = not any(f.severity in blocking_severities for f in findings)
    return ScanReport(
        target=str(target),
        passed=passed,
        files_scanned=files_scanned,
        total_bytes=total_bytes,
        findings=findings,
    )


def scan_skills_dir(skills_dir: Path, *, strict: bool = True) -> ScanReport:
    """Scan a collection directory of skills, enforcing file and byte caps per skill folder."""
    findings: list[Finding] = []
    if skills_dir.is_symlink():
        findings.append(Finding("CRITICAL", "SYMLINK-DIR", skills_dir.name, None, "Symlinks are forbidden inside P90 skills"))
        return ScanReport(str(skills_dir), False, 0, 0, findings)
    if not skills_dir.exists():
        findings.append(Finding("CRITICAL", "MISSING-TARGET", str(skills_dir), None, "Scan target does not exist"))
        return ScanReport(str(skills_dir), False, 0, 0, findings)

    resolved = skills_dir.resolve()
    if resolved.is_file():
        return scan_path(resolved, strict=strict)

    files_scanned = 0
    total_bytes = 0
    loose_files = 0
    loose_bytes = 0

    for child in sorted(resolved.iterdir(), key=lambda p: p.name):
        if child.name == ".DS_Store" or child.name in SKIP_DIR_NAMES:
            continue
        if child.is_symlink():
            code = "SYMLINK-FILE" if child.is_file() else "SYMLINK-DIR"
            findings.append(Finding("CRITICAL", code, child.name, None, "Symlinks are forbidden inside P90 skills"))
            continue
        if child.is_dir():
            sub_report = scan_path(child, strict=strict)
            files_scanned += sub_report.files_scanned
            total_bytes += sub_report.total_bytes
            for f in sub_report.findings:
                prefixed = f"{child.name}/{f.file}" if f.file else child.name
                findings.append(Finding(f.severity, f.code, prefixed, f.line, f.message))
        else:
            loose_files += 1
            files_scanned += 1
            if loose_files > MAX_FILES_PER_SKILL:
                findings.append(
                    Finding("CRITICAL", "FILE-COUNT-CAP", child.name, None, f"Skill exceeds max file count ({MAX_FILES_PER_SKILL})")
                )
                break
            fsize = _scan_single_file(child, child.name, findings)
            loose_bytes += fsize
            total_bytes += fsize
            if loose_bytes > MAX_TOTAL_BYTES:
                findings.append(
                    Finding("CRITICAL", "DIR-SIZE-CAP", child.name, None, f"Total skill size exceeds cap ({MAX_TOTAL_BYTES} bytes)")
                )
                break

    blocking_severities = {"CRITICAL", "HIGH", "MEDIUM"} if strict else {"CRITICAL", "HIGH"}
    passed = not any(f.severity in blocking_severities for f in findings)
    return ScanReport(
        target=str(resolved),
        passed=passed,
        files_scanned=files_scanned,
        total_bytes=total_bytes,
        findings=findings,
    )
