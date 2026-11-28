"""Render canonical Project 90 Markdown docs into styled, accessible site HTML pages.

Pure Python stdlib (zero external dependencies). Invoked automatically by `p90 build-site`
so on-site HTML docs stay in sync with source Markdown files in the repository.
"""
from __future__ import annotations

import html
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

REPO_URL = "https://github.com/Students-of-Local/project-90"
SITE_URL = "https://dbaney.com/p90/"


@dataclass(frozen=True)
class DocSpec:
    slug: str
    source_rel: str
    nav_key: str
    kicker: str
    default_title: str
    description: str


DOC_SPECS: tuple[DocSpec, ...] = (
    DocSpec(
        slug="p90-skill",
        source_rel="skill/SKILL.md",
        nav_key="p90-skill",
        kicker="Portable Agent Skill · skill/SKILL.md",
        default_title="P90 Skill — Zero-Failure Skills for ≤3B Models",
        description="Portable Project 90 agent skill for searching canonical tasks, running Stage 1 security scans, distilling skills, and verifying 0-failure ≤3B certification.",
    ),
    DocSpec(
        slug="lfm3-optimizer",
        source_rel="ops/lfm3-inference-optimisation/SKILL.md",
        nav_key="lfm3-optimizer",
        kicker="Inference Engineering · ops/lfm3-inference-optimisation/SKILL.md",
        default_title="LFM3 Inference Optimisation — Project 90 Edition",
        description="LFM3-specialized local inference optimization methodology for Liquid AI ≤2B hybrid ShortConv/SWA/KV models on laptops and consumer GPUs.",
    ),
    DocSpec(
        slug="security",
        source_rel="SECURITY.md",
        nav_key="security",
        kicker="Stage 1 Gate · SECURITY.md",
        default_title="Security & Trust Architecture — Project 90",
        description="Project 90 zero-execution AST/Unicode/entropy security scanning, ClamAV malware checks, and official vs. third-party certification boundaries.",
    ),
    DocSpec(
        slug="certification",
        source_rel="CERTIFICATION.md",
        nav_key="certification",
        kicker="Stage 2 Gate · CERTIFICATION.md",
        default_title="P90 Certification Standard — Project 90",
        description="Evidence-backed zero-failure reliability standard for ≤3B local model skills across blind held-out trials.",
    ),
    DocSpec(
        slug="methodology",
        source_rel="METHODOLOGY.md",
        nav_key="methodology",
        kicker="Research Protocol · METHODOLOGY.md",
        default_title="Methodology — Project 90",
        description="How Project 90 combines teacher-to-student skill distillation and deterministic P vs NP checkers to reach 0 failures on ≤3B models.",
    ),
    DocSpec(
        slug="objections",
        source_rel="docs/OBJECTIONS.md",
        nav_key="objections",
        kicker="Scholarly Disputation · docs/OBJECTIONS.md",
        default_title="Objections and Replies — Project 90",
        description="Scholastic disputation examining public and internal methodological critiques of Project 90, with numbered source notes, verdicts, and open questions.",
    ),
)

# Map repo-relative markdown links to on-site HTML doc pages (or canonical GitHub blobs)
INTERNAL_DOC_MAP: dict[str, str] = {
    "skill/SKILL.md": "./p90-skill.html",
    "ops/lfm3-inference-optimisation/SKILL.md": "./lfm3-optimizer.html",
    "SECURITY.md": "./security.html",
    "CERTIFICATION.md": "./certification.html",
    "METHODOLOGY.md": "./methodology.html",
    "docs/OBJECTIONS.md": "./objections.html",
    "docs/CRITIQUES.md": f"{REPO_URL}/blob/main/docs/CRITIQUES.md",
}

SITE_FOOTER_LICENSE_HTML = (
    'Models: Liquid AI LFM models are used under the '
    '<a href="https://www.liquid.ai/lfm-license">LFM Open License v1.0</a> '
    '(not Apache 2.0): free for research and non-profit use, and for commercial use only below US$10M annual revenue. '
    'See the <a href="https://www.liquid.ai/lfm-license">license</a>. Repository code: MIT.'
)

NAV_MARK_SVG = (
    '<svg viewBox="0 0 64 64" width="32" height="32" fill="none" aria-hidden="true">'
    '<rect x="1" y="1" width="62" height="62" rx="14" fill="var(--mark-bg)" stroke="var(--mark-stroke)" stroke-width="1.5"/>'
    '<path d="M 32 10 A 22 22 0 0 1 44.93 14.20" stroke="var(--mark-gap)" stroke-width="2.4" stroke-dasharray="2 2.2"/>'
    '<path d="M 44.93 14.20 A 22 22 0 1 1 32 10" stroke="var(--mark-arc)" stroke-width="5" stroke-linecap="butt"/>'
    '<circle cx="44.93" cy="14.20" r="2.4" fill="var(--mark-dot)"/>'
    '<g transform="translate(16.95 26.36) scale(0.106)" fill="var(--mark-fg)">'
    '<path fill-rule="evenodd" d="M 0 0 H 46 C 67 0 80 12 80 33 C 80 54 67 66 46 66 H 21 V 110 H 0 Z M 21 18 V 48 H 43 C 54 48 59 42 59 33 C 59 24 54 18 43 18 Z"/>'
    '<path fill-rule="evenodd" d="M 136 0 C 164 0 180 18 180 51 C 180 91 161 112 130 112 C 111 112 97 103 93 88 L 112 81 C 115 90 121 94 130 94 C 147 94 157 82 159 61 C 152 68 142 72 131 72 C 107 72 91 57 91 35 C 91 13 109 0 136 0 Z M 135 17 C 121 17 112 24 112 36 C 112 48 121 55 135 55 C 149 55 158 48 158 36 C 158 24 149 17 135 17 Z"/>'
    '<path fill-rule="evenodd" d="M 239 0 C 268 0 284 20 284 56 C 284 92 268 112 239 112 C 210 112 194 92 194 56 C 194 20 210 0 239 0 Z M 239 18 C 222 18 215 31 215 56 C 215 81 222 94 239 94 C 256 94 263 81 263 56 C 263 31 256 18 239 18 Z"/>'
    "</g></svg>"
)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Extract simple YAML frontmatter key/values (supporting folded '>' blocks) and return body."""
    if not text.startswith("---\n"):
        return {}, text
    end_idx = text.find("\n---\n", 4)
    if end_idx == -1:
        return {}, text
    fm_block = text[4:end_idx]
    body = text[end_idx + 5 :].lstrip("\n")
    meta: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []

    def flush() -> None:
        if current_key is not None:
            meta[current_key] = " ".join(s.strip() for s in buf if s.strip()).strip()

    for line in fm_block.splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m and not line.startswith(" "):
            flush()
            current_key = m.group(1)
            val = m.group(2).strip()
            buf = [] if val in (">", "|") else [val]
        elif current_key is not None:
            buf.append(line.strip())
    flush()
    return meta, body


def _slugify(text: str) -> str:
    plain = re.sub(r"`([^`]*)`", r"\1", text)
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", plain)
    plain = re.sub(r"[^a-zA-Z0-9\s-]", "", plain).strip().lower()
    return re.sub(r"[\s-]+", "-", plain) or "section"


def _rewrite_href(href: str, source_rel: str) -> str:
    href = href.strip()
    if href.startswith(("http://", "https://", "mailto:", "#")):
        return href
    if href.startswith("./") and href.endswith(".html"):
        return href
    if href in INTERNAL_DOC_MAP:
        return INTERNAL_DOC_MAP[href]
    base_dir = Path(source_rel).parent.as_posix()
    joined = href if base_dir in ("", ".") else f"{base_dir}/{href}"
    resolved = posixpath.normpath(joined).lstrip("./")
    if resolved in INTERNAL_DOC_MAP:
        return INTERNAL_DOC_MAP[resolved]
    return f"{REPO_URL}/blob/main/{resolved}"


def _render_inline(text: str, source_rel: str) -> str:
    # Protect inline code spans first
    code_spans: list[str] = []

    def _save_code(m: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    work = re.sub(r"`([^`]+)`", _save_code, text)
    work = html.escape(work, quote=False)

    # Markdown links [label](url)
    def _link(m: re.Match[str]) -> str:
        label = m.group(1)
        url = html.escape(_rewrite_href(m.group(2), source_rel), quote=True)
        return f'<a href="{url}">{label}</a>'

    work = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link, work)
    # Footnote / source-note markers [^1]
    work = re.sub(
        r"\[\^(\d+)\]",
        r'<sup class="fn-ref"><a href="#note-\1" aria-label="Source note \1">[\1]</a></sup>',
        work,
    )
    # Bold and italic
    work = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", work)
    work = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", work)

    for idx, snippet in enumerate(code_spans):
        work = work.replace(f"\x00CODE{idx}\x00", snippet)
    return work


def _disputation_heading_class(lvl: int, raw_text: str) -> str:
    if lvl == 2 and raw_text.startswith("Question "):
        return ' class="disp-question"'
    if lvl == 3:
        if raw_text.startswith("Objection "):
            return ' class="disp-objection"'
        if raw_text.startswith("On the contrary"):
            return ' class="disp-contrary"'
        if raw_text.startswith("I answer that"):
            return ' class="disp-answer"'
        if raw_text.startswith("Reply to Objection "):
            return ' class="disp-reply"'
    return ""


def _is_table_sep(line: str) -> bool:
    s = line.strip()
    if "|" not in s:
        return False
    cells = [c.strip() for c in s.strip("|").split("|")]
    return bool(cells) and all(re.match(r"^:?-{2,}:?$", c) for c in cells)


def markdown_to_html(md_text: str, source_rel: str) -> tuple[str, str | None, list[tuple[int, str, str]]]:
    """Convert Markdown body to semantic HTML, returning (html, first_h1, toc_entries)."""
    lines = md_text.splitlines()
    n = len(lines)
    i = 0
    out: list[str] = []
    first_h1: str | None = None
    toc: list[tuple[int, str, str]] = []
    used_ids: dict[str, int] = {}
    current_h2: str = ""

    def unique_id(text: str) -> str:
        base = _slugify(text)
        cnt = used_ids.get(base, 0)
        used_ids[base] = cnt + 1
        return base if cnt == 0 else f"{base}-{cnt}"

    def parse_list(
        start_idx: int,
        base_indent: int,
        ordered: bool,
        *,
        source_notes: bool = False,
    ) -> tuple[str, int]:
        tag = "ol" if ordered else "ul"
        items: list[str] = []
        idx = start_idx
        pat = re.compile(r"^(\s*)(\d+)\.\s+(.*)$") if ordered else re.compile(r"^(\s*)[-*]\s+(.*)$")

        while idx < n:
            line = lines[idx]
            if not line.strip():
                idx += 1
                continue
            m = pat.match(line)
            if not m or len(m.group(1)) != base_indent:
                break
            item_num = m.group(2) if ordered else None
            content = m.group(3) if ordered else m.group(2)
            parts = [_render_inline(content, source_rel)]
            idx += 1

            # Collect continuations, nested lists, or indented fenced code blocks
            while idx < n:
                nxt = lines[idx]
                if not nxt.strip():
                    # Look ahead to see if continuation follows at deeper indent
                    la = idx + 1
                    while la < n and not lines[la].strip():
                        la += 1
                    if la < n and (len(lines[la]) - len(lines[la].lstrip(" "))) > base_indent:
                        idx += 1
                        continue
                    break
                cur_indent = len(nxt) - len(nxt.lstrip(" "))
                if cur_indent <= base_indent:
                    break
                stripped = nxt.lstrip(" ")
                if stripped.startswith("```"):
                    lang = stripped[3:].strip()
                    idx += 1
                    code_lines: list[str] = []
                    while idx < n and not lines[idx].lstrip(" ").startswith("```"):
                        raw = lines[idx]
                        code_lines.append(raw[cur_indent:] if len(raw) >= cur_indent and raw[:cur_indent].isspace() else raw)
                        idx += 1
                    if idx < n:
                        idx += 1
                    cls = f' class="lang-{html.escape(lang)}"' if lang else ""
                    parts.append(f"<pre><code{cls}>{html.escape(chr(10).join(code_lines))}</code></pre>")
                elif re.match(r"^[-*]\s+", stripped):
                    sub_html, idx = parse_list(idx, cur_indent, ordered=False)
                    parts.append(sub_html)
                elif re.match(r"^\d+\.\s+", stripped):
                    sub_html, idx = parse_list(idx, cur_indent, ordered=True)
                    parts.append(sub_html)
                else:
                    parts.append(" " + _render_inline(stripped, source_rel))
                    idx += 1

            id_attr = f' id="note-{item_num}"' if (source_notes and item_num) else ""
            items.append(f"<li{id_attr}>{''.join(parts)}</li>")
        cls_attr = ' class="source-notes"' if source_notes else ""
        return f"<{tag}{cls_attr}>\n" + "\n".join(items) + f"\n</{tag}>", idx

    while i < n:
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue

        # Fenced code block
        if s.startswith("```"):
            lang = s[3:].strip()
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            cls = f' class="lang-{html.escape(lang)}"' if lang else ""
            out.append(f"<pre><code{cls}>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$", s) or re.match(r"^\*{3,}$", s):
            out.append("<hr>")
            i += 1
            continue

        # Headings
        hm = re.match(r"^(#{1,4})\s+(.*)$", s)
        if hm:
            lvl = len(hm.group(1))
            raw_text = hm.group(2).strip()
            if lvl == 1 and first_h1 is None:
                first_h1 = raw_text
                i += 1
                continue
            if lvl == 2:
                current_h2 = raw_text
            anchor = unique_id(raw_text)
            if lvl in (2, 3):
                toc.append((lvl, anchor, re.sub(r"`([^`]*)`", r"\1", raw_text)))
            h_cls = _disputation_heading_class(lvl, raw_text)
            out.append(f'<h{lvl} id="{anchor}"{h_cls}>{_render_inline(raw_text, source_rel)}</h{lvl}>')
            i += 1
            continue

        # Blockquote
        if s.startswith(">"):
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(f"<blockquote><p>{_render_inline(' '.join(q_lines), source_rel)}</p></blockquote>")
            continue

        # Table
        if "|" in s and i + 1 < n and _is_table_sep(lines[i + 1]):
            headers = [c.strip() for c in s.strip("|").split("|")]
            i += 2
            rows_html: list[str] = []
            while i < n and "|" in lines[i].strip() and lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                tds = "".join(f"<td>{_render_inline(c, source_rel)}</td>" for c in cells)
                rows_html.append(f"<tr>{tds}</tr>")
                i += 1
            ths = "".join(f"<th>{_render_inline(h, source_rel)}</th>" for h in headers)
            out.append(
                '<div class="table-wrap" tabindex="0"><table class="doc-table">'
                f"<thead><tr>{ths}</tr></thead><tbody>{''.join(rows_html)}</tbody></table></div>"
            )
            continue

        # Lists
        if re.match(r"^\s*[-*]\s+", line):
            indent = len(line) - len(line.lstrip(" "))
            list_html, i = parse_list(i, indent, ordered=False)
            out.append(list_html)
            continue
        if re.match(r"^\s*\d+\.\s+", line):
            indent = len(line) - len(line.lstrip(" "))
            is_notes = current_h2.strip().lower() == "source notes" and indent == 0
            list_html, i = parse_list(i, indent, ordered=True, source_notes=is_notes)
            out.append(list_html)
            continue

        # Paragraph
        p_lines = [s]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("#", "```", ">", "- ", "* "))
                or re.match(r"^\d+\.\s+", nxt)
                or re.match(r"^-{3,}$", nxt)
                or ("|" in nxt and i + 1 < n and _is_table_sep(lines[i + 1]))
            ):
                break
            p_lines.append(nxt)
            i += 1
        joined_p = " ".join(p_lines)
        p_cls = ' class="disp-meta"' if joined_p.startswith("*Verdict:") and joined_p.endswith("*") else ""
        out.append(f"<p{p_cls}>{_render_inline(joined_p, source_rel)}</p>")

    return "\n".join(out), first_h1, toc


def _nav_link(href: str, label: str, active: bool) -> str:
    cur = ' aria-current="page"' if active else ""
    return f'<a href="{href}"{cur}>{html.escape(label)}</a>'


def render_doc_page(spec: DocSpec, root: Path) -> str:
    src_path = root / spec.source_rel
    raw = src_path.read_text(encoding="utf-8")
    meta, body = parse_frontmatter(raw)
    body_html, h1_text, toc = markdown_to_html(body, spec.source_rel)
    page_h1 = h1_text or spec.default_title
    page_title = f"{page_h1} · Project 90"
    meta_desc = meta.get("description") or spec.description
    source_url = f"{REPO_URL}/blob/main/{spec.source_rel}"

    toc_html = ""
    h2_entries = [entry for entry in toc if entry[0] == 2]
    if len(h2_entries) >= 2:
        links = "".join(
            f'<li><a href="#{html.escape(aid)}">{html.escape(label)}</a></li>'
            for _, aid, label in h2_entries
        )
        toc_html = (
            '<nav class="doc-toc" aria-label="On this page">'
            '<span class="doc-toc-title">Contents</span>'
            f"<ol>{links}</ol>"
            "</nav>"
        )

    summary_html = (
        f'<p class="doc-summary">{html.escape(meta["description"])}</p>'
        if meta.get("description")
        else ""
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{html.escape(page_title)}</title>
  <meta name="description" content="{html.escape(meta_desc, quote=True)}">
  <link rel="canonical" href="{SITE_URL}{spec.slug}.html">
  <link rel="icon" type="image/svg+xml" href="./favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="./favicon-32.png">
  <link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon.png">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="Project 90">
  <meta property="og:title" content="{html.escape(page_title, quote=True)}">
  <meta property="og:description" content="{html.escape(meta_desc, quote=True)}">
  <meta property="og:url" content="{SITE_URL}{spec.slug}.html">
  <meta property="og:image" content="{SITE_URL}social-card.png">
  <link rel="stylesheet" href="./styles.css">
</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <div class="wrap">
    <header class="site-header">
      <a class="brand" href="./">
        {NAV_MARK_SVG}
        <span>
          <span class="brand-name">Project 90</span>
          <span class="brand-sub">Students of Local · Research Directory</span>
        </span>
      </a>
      <nav aria-label="Primary">
        {_nav_link("./p90-skill.html", "P90 Skill", spec.nav_key == "p90-skill")}
        {_nav_link("./lfm3-optimizer.html", "LFM3 Optimizer", spec.nav_key == "lfm3-optimizer")}
        {_nav_link("./security.html", "Security", spec.nav_key == "security")}
        <a href="{REPO_URL}">GitHub</a>
      </nav>
    </header>

    <main id="main" class="doc-article">
      <div class="doc-header">
        <div class="doc-meta-row">
          <span class="kicker">{html.escape(spec.kicker)}</span>
          <a class="source-link" href="{html.escape(source_url, quote=True)}">View source Markdown on GitHub</a>
        </div>
        <h1>{html.escape(page_h1)}</h1>
        {summary_html}
      </div>

      {toc_html}

      <div class="doc-prose">
        {body_html}
      </div>

      <nav class="doc-footer-nav" aria-label="Documentation">
        <a href="./">&larr; Back to P90 Directory &amp; Proof Table</a>
        <div class="doc-cross-links">
          {_nav_link("./p90-skill.html", "P90 Skill", spec.nav_key == "p90-skill")}
          {_nav_link("./lfm3-optimizer.html", "LFM3 Optimizer", spec.nav_key == "lfm3-optimizer")}
          {_nav_link("./security.html", "Security", spec.nav_key == "security")}
          {_nav_link("./certification.html", "Certification", spec.nav_key == "certification")}
          {_nav_link("./methodology.html", "Methodology", spec.nav_key == "methodology")}
          {_nav_link("./objections.html", "Objections", spec.nav_key == "objections")}
        </div>
      </nav>
    </main>

    <footer class="site-footer">
      <div class="foot-links">
        <a href="./">Directory</a>
        <a href="./certification.html">Certification</a>
        <a href="./methodology.html">Methodology</a>
        <a href="./objections.html">Objections</a>
        <a href="https://github.com/Students-of-Local/project-90">Students of Local</a>
        <a href="https://dbaney.com/">Donovan Baney</a>
        <a href="./catalog.json">catalog.json</a>
      </div>
      <div class="foot-note">Generated directly from <code>{html.escape(spec.source_rel)}</code> via <code>p90 build-site</code>.</div>
      <div class="foot-license">{SITE_FOOTER_LICENSE_HTML}</div>
    </footer>
  </div>
</body>
</html>
"""


def render_site_docs(root: Path, site_dir: Path) -> list[Path]:
    """Render all configured Markdown docs into styled HTML pages in site_dir."""
    site_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for spec in DOC_SPECS:
        src = root / spec.source_rel
        if not src.is_file():
            continue
        out_path = site_dir / f"{spec.slug}.html"
        out_path.write_text(render_doc_page(spec, root), encoding="utf-8")
        written.append(out_path)
    return written
