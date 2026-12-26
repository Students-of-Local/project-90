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
import concurrent.futures
import hashlib
import math
import multiprocessing
import os
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, TypeVar

# Hard resource caps (scanner self-defense)
MAX_FILE_BYTES = 512 * 1024        # 512 KB per file
MAX_TOTAL_BYTES = 2 * 1024 * 1024  # 2 MB per text skill folder
MAX_FILES_PER_SKILL = 64
MAX_TOTAL_BYTES_MULTIMODAL = 16 * 1024 * 1024  # 16 MB per multimodal skill with evals/assets/
MAX_FILES_PER_MULTIMODAL_SKILL = 200
MAX_AST_DEPTH = 120

ALLOWED_EXTENSIONS = {".md", ".json", ".jsonl", ".py", ".rs", ".go", ".zig", ".txt", ".csv", ".toml", ".yaml", ".yml"}
ALLOWED_MEDIA_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".wav"}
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
    ("CRITICAL", "REV-SHELL", re.compile(r"(?<![A-Za-z0-9_-])(?:nc|ncat|netcat|socat)(?![A-Za-z0-9_-])[^\n]{0,80}(?:(?<![A-Za-z0-9_-])(?:-e|-c)(?![A-Za-z0-9_-])|/bin/sh|/bin/bash|EXEC:)", re.I), "Reverse shell command pattern"),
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
    active_rules = [rule for rule in TEXT_RULES if rule[2].search(text)]
    has_hex = bool(HEX_ESCAPE_RE.search(text))
    has_b64 = any(
        "http" not in (tok := m.group(0)).lower()
        and "github" not in tok.lower()
        and _shannon_entropy(tok) >= 4.7
        for m in B64_CANDIDATE_RE.finditer(text)
    )
    if not (active_rules or has_hex or has_b64):
        return
    for lineno, line in enumerate(text.splitlines(), start=1):
        for sev, code, pat, desc in active_rules:
            if pat.search(line):
                findings.append(Finding(sev, code, rel_file, lineno, desc))
        if has_hex and HEX_ESCAPE_RE.search(line):
            findings.append(
                Finding("HIGH", "OBFUSCATED-HEX", rel_file, lineno, "Long hex/unicode escape sequence (>=8 escapes) detected")
            )
        if has_b64:
            for m in B64_CANDIDATE_RE.finditer(line):
                token = m.group(0)
                # Skip ordinary URLs and long markdown paths with slashes/hyphens unless high-entropy base64-like
                if "http" in token.lower() or "github" in token.lower():
                    continue
                entropy = _shannon_entropy(token)
                if entropy >= 4.7:
                    findings.append(
                        Finding(
                            "HIGH",
                            "OBFUSCATED-BLOB",
                            rel_file,
                            lineno,
                            f"High-entropy encoded blob ({len(token)} chars, H={entropy:.2f}) detected",
                        )
                    )
                    break


def _bounded_walk(tree: ast.AST, max_depth: int) -> list[ast.AST] | None:
    """Check depth one level at a time and retain ast.walk order for inspection."""
    nodes: list[ast.AST] = [tree]
    first = 0
    iter_children = ast.iter_child_nodes
    for _ in range(max_depth):
        stop = len(nodes)
        for i in range(first, stop):
            nodes.extend(iter_children(nodes[i]))
        if len(nodes) == stop:
            return nodes
        first = stop
    return None


_NAMED_DEF_TYPES = {ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef}
_DECODE_OBF_ATTRS = {"fromhex", "b64decode", "b32decode", "b16decode", "a85decode", "b85decode", "decompress"}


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
    ast_name = ast.Name
    ast_constant = ast.Constant
    ast_attribute = ast.Attribute
    ast_call = ast.Call
    ast_import = ast.Import
    ast_import_from = ast.ImportFrom
    named_defs = _NAMED_DEF_TYPES
    blocked_dunders = BLOCKED_DUNDER_ATTRS
    blocked_calls = BLOCKED_CALL_NAMES
    blocked_writes = BLOCKED_WRITE_METHODS
    decode_obf = _DECODE_OBF_ATTRS

    for node in nodes:
        node_type = type(node)

        if node_type is ast_name:
            nid = node.id
            if not nid.isascii():
                findings.append(Finding("CRITICAL", "PY-HOMOGLYPH", rel_file, node.lineno, f"Non-ASCII identifier {nid!r}"))
            if nid in blocked_dunders:
                findings.append(
                    Finding("CRITICAL", "PY-DUNDER-ESCAPE", rel_file, node.lineno, f"Blocked dunder reference `{nid}`")
                )

        elif node_type is ast_constant:
            val = node.value
            if isinstance(val, str) and val in blocked_dunders:
                findings.append(
                    Finding("CRITICAL", "PY-DUNDER-STRING", rel_file, node.lineno, f"Blocked dunder string literal {val!r} (possible getattr evasion)")
                )

        elif node_type is ast_attribute:
            if node.attr in blocked_dunders:
                findings.append(
                    Finding("CRITICAL", "PY-DUNDER-ESCAPE", rel_file, node.lineno, f"Blocked dunder introspection `.{node.attr}`")
                )

        elif node_type is ast_call:
            func = node.func
            func_type = type(func)
            if func_type is ast_name:
                fname = func.id
                if fname in blocked_calls:
                    findings.append(
                        Finding("CRITICAL", "PY-CALL-BLOCKED", rel_file, node.lineno, f"Blocked dynamic call `{fname}()`")
                    )
                elif fname == "chr":
                    chr_calls += 1
                elif fname == "open":
                    # Check if mode indicates write/append/create/update; checkers should use Path.read_text()
                    mode_val: str | None = None
                    if len(node.args) >= 2 and type(node.args[1]) is ast_constant and isinstance(node.args[1].value, str):
                        mode_val = node.args[1].value
                    for kw in node.keywords:
                        if kw.arg == "mode" and type(kw.value) is ast_constant and isinstance(kw.value.value, str):
                            mode_val = kw.value.value
                    if mode_val is None or any(ch in mode_val for ch in ("w", "a", "x", "+")):
                        if mode_val is not None:
                            findings.append(
                                Finding("CRITICAL", "PY-FS-WRITE", rel_file, node.lineno, f"Write/modify `open(..., {mode_val!r})` disallowed in skill scripts")
                            )
            elif func_type is ast_attribute:
                attr = func.attr
                if attr in blocked_writes or (attr == "replace" and len(node.args) == 1 and not node.keywords):
                    findings.append(
                        Finding("CRITICAL", "PY-FS-WRITE", rel_file, node.lineno, f"Disallowed write/exec method `.{attr}()` in read-only skill script")
                    )
                if attr in decode_obf:
                    findings.append(
                        Finding("CRITICAL", "PY-DECODE-OBF", rel_file, node.lineno, f"Obfuscated payload decoder `.{attr}()` disallowed in skill scripts")
                    )

        elif node_type in named_defs:
            if not node.name.isascii():
                findings.append(Finding("CRITICAL", "PY-HOMOGLYPH", rel_file, node.lineno, f"Non-ASCII symbol name {node.name!r}"))

        elif node_type is ast_import:
            lineno = node.lineno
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

        elif node_type is ast_import_from:
            lineno = node.lineno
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

    if chr_calls >= 4:
        findings.append(
            Finding("CRITICAL", "PY-CHR-OBF", rel_file, 1, f"Excessive `chr()` calls ({chr_calls}) indicating string-assembly obfuscation")
        )


_MAX_SESSION_FILES = 65536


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


def _validate_media_magic(ext: str, raw: bytes) -> str | None:
    """Return an error description if binary bytes do not match their declared media extension."""
    if ext == ".png":
        if not (raw.startswith(b"\x89PNG\r\n\x1a\n") and b"IEND" in raw[-64:]):
            return "Invalid PNG header or missing IEND trailer"
        return None
    if ext in {".jpg", ".jpeg"}:
        if not raw.startswith(b"\xff\xd8\xff"):
            return "Invalid JPEG magic header"
        return None
    if ext == ".webp":
        if not (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
            return "Invalid WebP RIFF header"
        return None
    if ext == ".wav":
        if not (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"):
            return "Invalid WAV RIFF/WAVE header"
        return None
    return f"Unsupported media extension {ext!r}"


def _scan_single_file(path: Path, rel_file: str, findings: list[Finding]) -> int:
    """Scan one regular file safely with strict size & binary checks. Returns file byte size."""
    st = os.lstat(path)
    size = st.st_size
    if size > MAX_FILE_BYTES:
        findings.append(
            Finding("CRITICAL", "SIZE-LIMIT", rel_file, None, f"File size {size} bytes exceeds cap ({MAX_FILE_BYTES} bytes)")
        )
        return size

    ext = path.suffix.lower()
    rel_parts = Path(rel_file).parts
    is_media_asset = len(rel_parts) >= 3 and rel_parts[:2] == ("evals", "assets") and ext in ALLOWED_MEDIA_EXTENSIONS

    if not is_media_asset and ext not in ALLOWED_EXTENSIONS:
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
    digest = hashlib.sha256(raw).digest() if session is not None else None
    if session is not None and session.files.get(key) == digest:
        session.hits += 1
        return size
    before = len(findings)
    for magic, label in BINARY_MAGICS:
        if raw.startswith(magic):
            findings.append(Finding("CRITICAL", "BINARY-MAGIC", rel_file, None, f"Disguised binary detected: {label}"))
            return size

    if is_media_asset:
        err = _validate_media_magic(ext, raw)
        if err is not None:
            findings.append(Finding("CRITICAL", "INVALID-MEDIA-MAGIC", rel_file, None, err))
        elif (session is not None and digest is not None and len(findings) == before
              and key not in session.files and len(session.files) < _MAX_SESSION_FILES):
            session.files[key] = digest
            session.size += len(digest)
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

    if (session is not None and digest is not None and len(findings) == before
            and key not in session.files and len(session.files) < _MAX_SESSION_FILES):
        session.files[key] = digest
        session.size += len(digest)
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
        assets_dir = target / "evals" / "assets"
        has_media_assets = assets_dir.is_dir() and not assets_dir.is_symlink()
        max_files = MAX_FILES_PER_MULTIMODAL_SKILL if has_media_assets else MAX_FILES_PER_SKILL
        max_total = MAX_TOTAL_BYTES_MULTIMODAL if has_media_assets else MAX_TOTAL_BYTES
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
                if files_scanned > max_files:
                    findings.append(
                        Finding("CRITICAL", "FILE-COUNT-CAP", rel, None, f"Skill exceeds max file count ({max_files})")
                    )
                    break
                total_bytes += _scan_single_file(fpath, rel, findings)
                if total_bytes > max_total:
                    findings.append(
                        Finding("CRITICAL", "DIR-SIZE-CAP", rel, None, f"Total skill size exceeds cap ({max_total} bytes)")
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


_T = TypeVar("_T")
_R = TypeVar("_R")
_WORKER_SESSION: _CleanFiles | None = None
_IN_WORKER = False


def _init_worker_session(clean_files: dict[tuple[Path, str], bytes] | None) -> None:
    global _WORKER_SESSION, _IN_WORKER
    _IN_WORKER = True
    if clean_files is not None:
        _WORKER_SESSION = _CleanFiles(dict(clean_files), size=sum(len(v) for v in clean_files.values()))
        _clean_files.set(_WORKER_SESSION)
    else:
        _WORKER_SESSION = None


def _run_worker_batch(
    args: tuple[Callable[[_T], _R], list[_T]],
) -> tuple[bool, list[_R] | BaseException, int, dict[tuple[Path, str], bytes]]:
    fn, batch = args
    sess = _WORKER_SESSION
    before_hits = sess.hits if sess is not None else 0
    before_keys = set(sess.files) if sess is not None else set()
    try:
        out = [fn(item) for item in batch]
    except Exception as exc:
        return False, exc, 0, {}
    if sess is None:
        return True, out, 0, {}
    added = {k: v for k, v in sess.files.items() if k not in before_keys}
    return True, out, sess.hits - before_hits, added


def _worker_count(item_count: int, *, min_items: int = 32) -> int:
    if item_count <= 1 or item_count < min_items or _IN_WORKER or multiprocessing.current_process().daemon:
        return 1
    raw = os.environ.get("P90_SCAN_WORKERS")
    if raw is not None:
        try:
            return max(1, min(int(raw), 16))
        except ValueError:
            return 1
    return max(1, min(os.cpu_count() or 1, 8))


def parallel_skill_map(items: list[_T], fn: Callable[[_T], _R], *, min_items: int = 32) -> list[_R]:
    """Map a top-level picklable callable over skill items, preserving exact input order and scan_session state."""
    workers = _worker_count(len(items), min_items=min_items)
    if workers <= 1:
        return [fn(item) for item in items]
    session = _clean_files.get()
    clean_snapshot = dict(session.files) if session is not None else None
    enumerated = list(enumerate(items))
    indexed_batches = [group for i in range(workers) if (group := enumerated[i::workers])]
    work_batches = [(fn, [item for _, item in group]) for group in indexed_batches]
    results: list[Any] = [None] * len(items)
    try:
        with concurrent.futures.ProcessPoolExecutor(
            max_workers=len(work_batches),
            initializer=_init_worker_session,
            initargs=(clean_snapshot,),
        ) as pool:
            batch_results = list(pool.map(_run_worker_batch, work_batches))
    except (OSError, PermissionError):
        return [fn(item) for item in items]
    for group, (ok, payload, delta_hits, added) in zip(indexed_batches, batch_results):
        if not ok:
            assert isinstance(payload, BaseException)
            raise payload
        assert isinstance(payload, list)
        for (orig_idx, _), res in zip(group, payload):
            results[orig_idx] = res
        if session is not None:
            session.hits += delta_hits
            for key, digest in added.items():
                if key not in session.files and len(session.files) < _MAX_SESSION_FILES:
                    session.files[key] = digest
                    session.size += len(digest)
    return results


def _scan_child_dir(args: tuple[Path, bool]) -> tuple[str, ScanReport]:
    child, strict = args
    return child.name, scan_path(child, strict=strict)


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

    children = sorted(resolved.iterdir(), key=lambda p: p.name)
    dir_children = [
        child for child in children
        if child.name != ".DS_Store" and child.name not in SKIP_DIR_NAMES
        and not child.is_symlink() and child.is_dir()
    ]
    session = _clean_files.get()
    # Skip worker startup when the active scan_session already holds cached digests for these skills.
    if session is not None and len(session.files) >= len(dir_children):
        precomputed: dict[str, ScanReport] = {}
    else:
        precomputed = dict(parallel_skill_map([(child, strict) for child in dir_children], _scan_child_dir))

    files_scanned = 0
    total_bytes = 0
    loose_files = 0
    loose_bytes = 0

    for child in children:
        if child.name == ".DS_Store" or child.name in SKIP_DIR_NAMES:
            continue
        if child.is_symlink():
            code = "SYMLINK-FILE" if child.is_file() else "SYMLINK-DIR"
            findings.append(Finding("CRITICAL", code, child.name, None, "Symlinks are forbidden inside P90 skills"))
            continue
        if child.is_dir():
            sub_report = precomputed.get(child.name)
            if sub_report is None:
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
