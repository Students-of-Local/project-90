#!/usr/bin/env python3
"""Deterministic renderer for academic-bibliography-manage."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

STYLES = {
  "apa": "apa-7", "apa-7": "apa-7", "apa-6": "apa-6", "mla": "mla-9", "mla-9": "mla-9",
  "chicago": "chicago-18-nb", "chicago-18-nb": "chicago-18-nb", "ieee": "ieee-2023",
  "ieee-2023": "ieee-2023", "ama": "ama-11", "ama-11": "ama-11", "harvard": "harvard-12", "harvard-12": "harvard-12",
}
LIST_ED = frozenset({"apa-7", "mla-9", "chicago-18-nb", "ieee-2023", "ama-11", "harvard-12"})
AUDIT_ED = LIST_ED | {"apa-6"}
CONV_ED = frozenset({"apa-7", "mla-9", "chicago-18-nb", "ieee-2023"})
NUM_ED = frozenset({"ieee-2023", "ama-11"})
STOPS = frozenset({"a", "an", "the", "of", "in", "on", "for", "to", "and", "at", "by", "with", "from"})
RIS_OK = frozenset({"TY", "AU", "PY", "TI", "JO", "T2", "VL", "IS", "SP", "EP", "DO", "PB", "ER"})
R2B = {"JOUR": "article", "BOOK": "book", "CONF": "inproceedings"}
B2C = {"article": "article-journal", "book": "book", "inproceedings": "paper-conference"}
B2R = {"article": "JOUR", "book": "BOOK", "inproceedings": "CONF"}
BREQ = {"article": ("author", "title", "journal", "year"), "book": ("author", "title", "publisher", "year"), "inproceedings": ("author", "title", "booktitle", "year")}
IDS = frozenset({"doi", "isbn-10", "isbn-13", "issn", "orcid", "arxiv", "auto"})
DOI_PFX = ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:")
ISBN_PFX = ("isbn-13:", "isbn-10:", "isbn13:", "isbn10:", "isbn:", "isbn-13", "isbn-10", "isbn")
AX_PFX = ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "arxiv:")
OR_PFX = ("https://orcid.org/", "http://orcid.org/", "orcid:")

DOI_RE = re.compile(r"^10\.[0-9]{4,9}/[^\s]+$")
AX_RE = re.compile(r"^([0-9]{2})([0-9]{2})\.([0-9]{4,5})(v[1-9][0-9]*)?$", re.I)
RIS_RE = re.compile(r"^([A-Z0-9]{2})\s+-\s*(.*)$")
YL_RE = re.compile(r"^([0-9]{4})([a-z])?$")
DASH1_RE = re.compile(r"^[0-9]+-[0-9]+$")
WORD_RE = re.compile(r"[a-z0-9]+")
ALPHA_RE = re.compile(r"[A-Za-z]+")
AZ = "abcdefghijklmnopqrstuvwxyz"

REQ_FIELDS = {
  "acad-bib-add-reference": ("style", "existing_entries", "new_entry"),
  "acad-bib-format-list": ("style", "entries"),
  "acad-bib-intext-audit": ("style", "intext_citations", "bibliography"),
  "acad-bib-dedupe-merge": ("records",),
  "acad-bib-bibtex-lint-convert": ("bibtex", "style"),
  "acad-bib-ris-convert": ("ris_text", "style"),
  "acad-bib-doi-isbn-validate": ("id_type", "identifier"),
  "acad-bib-citekey-generate": ("entries",),
}
ALLOWED_FIELDS = {
  "acad-bib-add-reference": frozenset({"style", "existing_entries", "new_entry", "insert_index"}),
  "acad-bib-format-list": frozenset({"style", "entries", "use_3em_dash"}),
  "acad-bib-intext-audit": frozenset({"style", "intext_citations", "bibliography"}),
  "acad-bib-dedupe-merge": frozenset({"records"}),
  "acad-bib-bibtex-lint-convert": frozenset({"bibtex", "style"}),
  "acad-bib-ris-convert": frozenset({"ris_text", "style"}),
  "acad-bib-doi-isbn-validate": frozenset({"id_type", "identifier"}),
  "acad-bib-citekey-generate": frozenset({"entries", "existing_keys"}),
}


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
  d: dict[str, Any] = {}
  for k, v in pairs:
    if k in d:
      raise ValueError(f"dup:{k}")
    d[k] = v
  return d


def _bad_c(tok: str) -> Any:
  raise ValueError(f"const:{tok}")


def _loads(raw: str) -> Any:
  return json.loads(raw, object_pairs_hook=_no_dup, parse_constant=_bad_c)


def _err(tid: str, code: str) -> dict[str, Any]:
  return {"task_id": tid, "status": "invalid", "error": code}


def _miss(tid: str, cols: list[str]) -> dict[str, Any]:
  return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(cols))}


def _int_in(v: Any, lo: int, hi: int) -> int | None:
  return v if type(v) is int and lo <= v <= hi else None


def _dig(s: str) -> bool:
  return bool(s) and all("0" <= c <= "9" for c in s)


def _cstr(v: Any, cap: int = 16384) -> str | None:
  if type(v) is not str or not v or len(v) > cap or v != v.strip():
    return None
  return None if any(ord(c) < 32 or ord(c) == 127 for c in v) else v


def _fold(s: str) -> str:
  return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _style(v: Any, pool: frozenset[str]) -> str | None:
  s = _cstr(v, 40)
  ed = STYLES.get(s.lower()) if s is not None else None
  return ed if ed in pool else None


def _yr(raw: str) -> int | None:
  s = raw.strip()
  if len(s) != 4 or not _dig(s):
    return None
  y = int(s)
  return y if 1450 <= y <= 2100 else None


def _doi(raw: str) -> str | None:
  s = raw.strip()
  lo = s.lower()
  for p in DOI_PFX:
    if lo.startswith(p):
      s = s[len(p):].strip()
      break
  return s.lower() if s and DOI_RE.fullmatch(s) else None


def _auth1(raw: str) -> dict[str, str] | None:
  s = raw.strip()
  if not s:
    return None
  if "," in s:
    f, g = (p.strip() for p in s.split(",", 1))
    if not f or not g:
      return None
  else:
    ps = s.split()
    f, g = (ps[0], "") if len(ps) == 1 else (ps[-1], " ".join(ps[:-1]))
  fn = "".join(c for c in _fold(f).lower() if "a" <= c <= "z")
  if not fn:
    return None
  ts = ALPHA_RE.findall(_fold(g))
  return {"f": f, "g": g, "fn": fn, "is": " ".join(t[0].upper() + "." for t in ts), "it": "".join(t[0].upper() + "." for t in ts), "ia": "".join(t[0].upper() for t in ts), "io": "".join(t[0].lower() for t in ts)}


def _auths(raw: str, sep: str = "&") -> list[dict[str, str]] | None:
  ps = [p.strip() for p in (re.split(r"\s+and\s+", raw.strip(), flags=re.I) if sep == "and" else raw.split(sep))]
  if not ps or any(not p for p in ps):
    return None
  out = [_auth1(p) for p in ps]
  return None if any(a is None for a in out) else out  # type: ignore[return-value]


def _tkey(t: str) -> str:
  ws = WORD_RE.findall(_fold(t).lower())
  return " ".join(ws[1:] if len(ws) > 1 and ws[0] in ("a", "an", "the") else ws)


def _akey(au: list[dict[str, str]]) -> tuple[tuple[str, str], ...]:
  return tuple((a["fn"], a["io"]) for a in au)


def _pipe_ref(raw: str) -> tuple[dict[str, Any] | None, str | None]:
  ps = [p.strip() for p in raw.split("|")]
  if len(ps) < 4 or len(ps) > 8:
    return None, "bad_entry"
  ps += [""] * (8 - len(ps))
  au = _auths(ps[0], "&")
  if not au or not ps[2] or not ps[3]:
    return None, "bad_entry"
  y = _yr(ps[1])
  if y is None:
    return None, "bad_year"
  dn = ""
  if ps[7]:
    dn = _doi(ps[7]) or ""
    if not dn:
      return None, "bad_entry"
  return {"au": au, "y": y, "t": ps[2], "v": ps[3], "vol": ps[4], "iss": ps[5], "pg": ps[6], "doi": dn}, None


def _dot(s: str) -> str:
  return s if s.endswith((".", "!", "?")) else s + "."


def _fmt(r: dict[str, Any], ed: str, yd: str, num: int = 1, dash: bool = False) -> str:
  au, vol, iss, pg, vn, ti, doi = r["au"], r["vol"], r["iss"], r["pg"], r["v"], r["t"], r["doi"]
  art = bool(vol or pg)
  if ed == "apa-7":
    ns = [f"{a['f']}, {a['is']}" if a["is"] else a["f"] for a in au]
    astr = ns[0] if len(ns) == 1 else (", ".join(ns[:-1]) + ", & " + ns[-1] if len(ns) <= 20 else ", ".join(ns[:19]) + ", ... " + ns[-1])
    tl = (vn + (f", {vol}({iss})" if (vol and iss) else (f", {vol}" if vol else "")) + (f", {pg}" if pg else "") + ".") if art else _dot(vn)
    return f"{astr} ({yd}). {_dot(ti)} {tl}" + (f" https://doi.org/{doi}" if doi else "")
  if ed == "mla-9":
    f1 = f"{au[0]['f']}, {au[0]['g']}" if au[0]["g"] else au[0]["f"]
    astr = _dot(f1) if len(au) == 1 else (_dot(f"{f1}, and {f'{au[1]['g']} {au[1]['f']}'.strip()}") if len(au) == 2 else f"{f1}, et al.")
    if art:
      bs = [vn] + ([f"vol. {vol}"] if vol else []) + ([f"no. {iss}"] if iss else []) + [yd] + ([f"pp. {pg}"] if pg else [])
      bd = f'"{_dot(ti)}" ' + ", ".join(bs) + "."
    else:
      bd = f"{_dot(ti)} {vn}, {yd}."
    return f"{astr} {bd}" + (f" https://doi.org/{doi}." if doi else "")
  if ed == "chicago-18-nb":
    if dash:
      astr = "---."
    else:
      f1 = f"{au[0]['f']}, {au[0]['g']}" if au[0]["g"] else au[0]["f"]
      if len(au) == 1:
        astr = _dot(f1)
      elif len(au) <= 6:
        rs = [f"{a['g']} {a['f']}".strip() for a in au[1:]]
        astr = _dot(f1 + ", " + ", ".join(rs[:-1]) + (", and " if len(rs) > 1 else "and ") + rs[-1])
      else:
        astr = f"{f1}, {', '.join(f'{a['g']} {a['f']}'.strip() for a in au[1:3])}, et al."
    if art:
      vp = (f"{vn} {vol}" if vol else vn) + (f", no. {iss}" if iss else "") + f" ({yd})" + (f": {pg}" if pg else "")
      bd = f'"{_dot(ti)}" {vp}.'
    else:
      bd = f"{_dot(ti)} {vn}, {yd}."
    return f"{astr} {bd}" + (f" https://doi.org/{doi}." if doi else "")
  if ed == "harvard-12":
    ns = [f"{a['f']}, {a['it']}" if a["it"] else a["f"] for a in au]
    astr = ns[0] if len(ns) == 1 else (f"{ns[0]} and {ns[1]}" if len(ns) == 2 else ", ".join(ns[:-1]) + " and " + ns[-1])
    if art:
      bs = [f"'{ti}'", vn] + ([f"{vol}({iss})" if iss else vol] if vol else []) + ([f"pp. {pg}"] if pg else [])
      bd = ", ".join(bs) + "."
    else:
      bd = f"{_dot(ti)} {_dot(vn)}"
    return f"{astr} ({yd}) {bd}" + (f" Available at: https://doi.org/{doi}." if doi else "")
  if ed == "ieee-2023":
    ns = [f"{a['is']} {a['f']}".strip() for a in au]
    astr = ns[0] if len(ns) == 1 else (f"{ns[0]} and {ns[1]}" if len(ns) == 2 else (", ".join(ns[:-1]) + ", and " + ns[-1] if len(ns) <= 6 else f"{ns[0]} et al."))
    if art:
      bs = [vn] + ([f"vol. {vol}"] if vol else []) + ([f"no. {iss}"] if iss else []) + ([f"pp. {pg}"] if pg else []) + [yd]
      bd = f'"{ti}," ' + ", ".join(bs) + "."
    else:
      bd = f"{_dot(ti)} {vn}, {yd}."
    return f"[{num}] {astr}, {bd}" + (f" doi: {doi}." if doi else "")
  ns = [f"{a['f']} {a['ia']}".strip() for a in au]
  astr = ", ".join(ns) + "." if len(ns) <= 6 else ", ".join(ns[:3]) + ", et al."
  if art:
    vs = f"{yd};" + (f"{vol}({iss})" if (vol and iss) else vol) + (f":{pg}" if pg else "")
    bd = f"{_dot(ti)} {vn}. {vs}."
  else:
    bd = f"{_dot(ti)} {vn}; {yd}."
  return f"{num}. {astr} {bd}" + (f" doi:{doi}" if doi else "")


def _sort_fmt(recs: list[dict[str, Any]], ed: str, dash_ok: bool = False) -> tuple[list[str], list[str], bool, list[int]]:
  idxed = list(enumerate(recs))
  if ed in NUM_ED:
    return [_fmt(r, ed, str(r["y"]), num=p) for p, (_, r) in enumerate(idxed, 1)], [], False, [i for i, _ in idxed]
  idxed.sort(key=lambda x: (_akey(x[1]["au"]), x[1]["y"], _tkey(x[1]["t"]), x[0]))
  cnt: dict[Any, int] = {}
  for _, r in idxed:
    gk = (_akey(r["au"]), r["y"])
    cnt[gk] = cnt.get(gk, 0) + 1
  seen: dict[Any, int] = {}
  dis, out, ud, prev = [], [], False, None
  for _, r in idxed:
    ak = _akey(r["au"])
    gk = (ak, r["y"])
    if cnt[gk] > 1:
      p = seen.get(gk, 0)
      seen[gk] = p + 1
      yd = f"{r['y']}{AZ[p]}"
      dis.append(yd)
    else:
      yd = str(r["y"])
    ad = bool(dash_ok and ed == "chicago-18-nb" and len(r["au"]) == 1 and prev == ak)
    ud = ud or ad
    out.append(_fmt(r, ed, yd, dash=ad))
    prev = ak if len(r["au"]) == 1 else None
  return out, sorted(dis), ud, [i for i, _ in idxed]


def _chk10(c: str) -> bool:
  return len(c) == 10 and _dig(c[:9]) and (c[9] == "X" or "0" <= c[9] <= "9") and sum((10 - i) * (10 if c[i] == "X" else int(c[i])) for i in range(10)) % 11 == 0


def _to13(c10: str) -> str:
  b = "978" + c10[:9]
  return b + str((10 - (sum(int(b[i]) * (1 if i % 2 == 0 else 3) for i in range(12)) % 10)) % 10)


def _chk13(c: str) -> bool:
  return len(c) == 13 and _dig(c) and c[:3] in ("978", "979") and sum(int(c[i]) * (1 if i % 2 == 0 else 3) for i in range(13)) % 10 == 0


def _to10(c13: str) -> str | None:
  if not c13.startswith("978"):
    return None
  b = c13[3:12]
  r = (11 - (sum((10 - i) * int(b[i]) for i in range(9)) % 11)) % 11
  return b + ("X" if r == 10 else str(r))


def _chk_issn(c: str) -> bool:
  return len(c) == 8 and _dig(c[:7]) and (c[7] == "X" or "0" <= c[7] <= "9") and sum((8 - i) * (10 if c[i] == "X" else int(c[i])) for i in range(8)) % 11 == 0


def _chk_orcid(c: str) -> bool:
  if len(c) != 16 or not _dig(c[:15]) or (c[15] != "X" and not ("0" <= c[15] <= "9")):
    return False
  t = 0
  for ch in c[:15]:
    t = (t + int(ch)) * 2
  r = (12 - (t % 11)) % 11
  return c[15] == ("X" if r == 10 else str(r))


def _arxiv(raw: str) -> tuple[str, str] | None:
  s = raw.strip()
  lo = s.lower()
  for p in AX_PFX:
    if lo.startswith(p):
      s = s[len(p):].strip()
      break
  m = AX_RE.fullmatch(s)
  if not m or not (1 <= int(m.group(2)) <= 12):
    return None
  b = f"{m.group(1)}{m.group(2)}.{m.group(3)}"
  return f"{b}{(m.group(4) or '').lower()}", b


def _base_key(au: list[dict[str, str]], y: int, t: str) -> str | None:
  ws = WORD_RE.findall(_fold(t).lower())
  if not ws:
    return None
  return f"{au[0]['fn']}{y}{next((w for w in ws if w not in STOPS), ws[0])}"


def _strip_id(raw: str, pfxs: tuple[str, ...]) -> str:
  s = raw.strip()
  lo = s.lower()
  for p in pfxs:
    if lo.startswith(p):
      s = s[len(p):].strip()
      break
  return s.replace("-", "").replace(" ", "").upper()


def _h_add(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  ed = _style(d["style"], LIST_ED)
  if ed is None:
    return _err(tid, "bad_style")
  rx, rn = _cstr(d["existing_entries"]), _cstr(d["new_entry"], 2048)
  if rx is None or rn is None or ";" in rn:
    return _err(tid, "bad_entry")
  ex = [p.strip() for p in rx.split(";")]
  if not ex or len(ex) > 50 or any(not p for p in ex):
    return _err(tid, "bad_entry")
  recs = []
  for p in ex:
    rc, ec = _pipe_ref(p)
    if ec or rc is None:
      return _err(tid, ec or "bad_entry")
    recs.append(rc)
  nr, nec = _pipe_ref(rn)
  if nec or nr is None:
    return _err(tid, nec or "bad_entry")
  iv, idx = d.get("insert_index"), None
  if iv is not None:
    idx = _int_in(iv, 1, len(recs) + 1)
    if idx is None:
      return _err(tid, "bad_index")
  nsig = (_akey(nr["au"]), nr["y"], _tkey(nr["t"]))
  if any((_akey(r["au"]), r["y"], _tkey(r["t"])) == nsig for r in recs):
    return _err(tid, "duplicate_entry")
  if ed in NUM_ED:
    p0 = (idx - 1) if idx is not None else len(recs)
    fm, ds, _, _ = _sort_fmt(recs[:p0] + [nr] + recs[p0:], ed)
    return {"task_id": tid, "status": "valid", "resolved_edition": ed, "order_mode": "numbered", "inserted_position": p0 + 1, "disambiguated_years": ds, "entry_count": len(fm), "entries": fm}
  ar, gc = recs + [nr], {}
  for r in ar:
    gk = (_akey(r["au"]), r["y"])
    gc[gk] = gc.get(gk, 0) + 1
    if gc[gk] > 26:
      return _err(tid, "bad_entry")
  fm, ds, _, ord_m = _sort_fmt(ar, ed)
  return {"task_id": tid, "status": "valid", "resolved_edition": ed, "order_mode": "alphabetical", "inserted_position": ord_m.index(len(recs)) + 1, "disambiguated_years": ds, "entry_count": len(fm), "entries": fm}


def _h_fmt_list(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  ed = _style(d["style"], LIST_ED)
  if ed is None:
    return _err(tid, "bad_style")
  re_s = _cstr(d["entries"])
  if re_s is None:
    return _err(tid, "bad_entry")
  ud = d.get("use_3em_dash")
  if ud is not None and type(ud) is not bool:
    return _err(tid, "bad_flag")
  ps = [p.strip() for p in re_s.split(";")]
  if not ps or len(ps) > 50 or any(not p for p in ps):
    return _err(tid, "bad_entry")
  recs, gc = [], {}
  for p in ps:
    rc, ec = _pipe_ref(p)
    if ec or rc is None:
      return _err(tid, ec or "bad_entry")
    recs.append(rc)
    gk = (_akey(rc["au"]), rc["y"])
    gc[gk] = gc.get(gk, 0) + 1
    if gc[gk] > 26:
      return _err(tid, "bad_entry")
  fm, ds, used_d, _ = _sort_fmt(recs, ed, dash_ok=bool(ud))
  return {"task_id": tid, "status": "valid", "resolved_edition": ed, "order_mode": "numbered" if ed in NUM_ED else "alphabetical", "used_3em_dash": used_d, "disambiguated_years": ds, "entry_count": len(fm), "entries": fm}


def _parse_cit(raw: str) -> dict[str, Any] | None:
  if "," not in raw:
    return None
  lf, rt = (s.strip() for s in raw.rsplit(",", 1))
  m = YL_RE.fullmatch(rt)
  if not m or not (1450 <= int(m.group(1)) <= 2100):
    return None
  et = bool(re.search(r"\bet\s+al\.?$", lf, re.I))
  if et:
    lf = re.sub(r",?\s*\bet\s+al\.?$", "", lf, flags=re.I).strip()
  ch = [c.strip() for c in re.split(r"\s*&\s*|\s+and\s+|,", lf) if c.strip()] if lf else []
  ns = ["".join(c for c in _fold(x).lower() if "a" <= c <= "z") for x in ch]
  return {"raw": raw, "ns": ns, "et": et, "yl": rt, "by": m.group(1)} if (ns and all(ns)) else None


def _h_audit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  ed = _style(d["style"], AUDIT_ED)
  if ed is None:
    return _err(tid, "bad_style")
  ri, rb = _cstr(d["intext_citations"]), _cstr(d["bibliography"])
  if ri is None:
    return _err(tid, "bad_citation")
  if rb is None:
    return _err(tid, "bad_bibliography")
  ip, bp = [p.strip() for p in ri.split(";")], [p.strip() for p in rb.split(";")]
  if not ip or len(ip) > 100 or any(not p for p in ip):
    return _err(tid, "bad_citation")
  if not bp or len(bp) > 100 or any(not p for p in bp):
    return _err(tid, "bad_bibliography")
  if ed in NUM_ED:
    bm: dict[int, str] = {}
    for x in bp:
      cs = [c.strip() for c in x.split("|")]
      if len(cs) != 3 or not _dig(cs[0]) or not (1 <= int(cs[0]) <= 500):
        return _err(tid, "bad_bibliography")
      num = int(cs[0])
      if num in bm:
        return _err(tid, "dup_bib_entry")
      au, m = _auths(cs[1], "&"), YL_RE.fullmatch(cs[2])
      if not au or not m or not (1450 <= int(m.group(1)) <= 2100):
        return _err(tid, "bad_bibliography")
      bm[num] = f"[{num}] {au[0]['f']}, {cs[2]}" if ed == "ieee-2023" else f"{num}. {au[0]['f']}, {cs[2]}"
    cn, ms = set(), set()
    for x in ip:
      s = x[1:-1].strip() if (x.startswith("[") and x.endswith("]")) else x
      if not _dig(s) or not (1 <= int(s) <= 500):
        return _err(tid, "bad_citation")
      n = int(s)
      if n in bm:
        cn.add(n)
      else:
        ms.add(f"[{n}]" if ed == "ieee-2023" else str(n))
    uc, ml = sorted(v for k, v in bm.items() if k not in cn), sorted(ms)
    return {"task_id": tid, "status": "valid", "resolved_edition": ed, "intext_count": len(ip), "bibliography_count": len(bm), "uncited_references": uc, "missing_from_bibliography": ml, "etal_edition_violations": [], "year_letter_mismatches": [], "clean_bijection": not (uc or ml)}

  be, sb = [], set()
  for x in bp:
    cs = [c.strip() for c in x.split("|")]
    if len(cs) != 2:
      return _err(tid, "bad_bibliography")
    au, m = _auths(cs[0], "&"), YL_RE.fullmatch(cs[1])
    if not au or not m or not (1450 <= int(m.group(1)) <= 2100):
      return _err(tid, "bad_bibliography")
    sn = tuple(a["fn"] for a in au)
    if (sn, cs[1]) in sb:
      return _err(tid, "dup_bib_entry")
    sb.add((sn, cs[1]))
    be.append({"sn": sn, "ac": len(au), "yl": cs[1], "by": m.group(1), "dp": f"{au[0]['f']}, {cs[1]}"})
  cits = [_parse_cit(x) for x in ip]
  if any(c is None for c in cits):
    return _err(tid, "bad_citation")
  ci, mn, mb, ym, ev = set(), {}, set(), set(), set()
  for c in cits:
    assert c is not None
    f0 = c["ns"][0]
    ex = [i for i, b in enumerate(be) if b["sn"][0] == f0 and b["yl"] == c["yl"]]
    ch = ex[0] if len(ex) == 1 else next((i for i in ex if tuple(c["ns"]) == be[i]["sn"]), ex[0] if ex else None)
    if ch is None:
      (ym if any(b["sn"][0] == f0 and b["by"] == c["by"] for b in be) else mb).add(c["raw"])
      continue
    ci.add(ch)
    mn[ch] = mn.get(ch, 0) + 1
    ac, m_no = be[ch]["ac"], mn[ch]
    need = (ac >= 3) if ed in ("apa-7", "mla-9") else (((ac >= 6) or (3 <= ac <= 5 and m_no >= 2)) if ed == "apa-6" else (ac >= 4))
    if need and (not c["et"] or len(c["ns"]) != 1):
      ev.add(f"{c['raw']}: expected et al.")
    elif not need and c["et"]:
      ev.add(f"{c['raw']}: unexpected et al.")
  uc, ml, el, yl = sorted(b["dp"] for i, b in enumerate(be) if i not in ci), sorted(mb), sorted(ev), sorted(ym)
  return {"task_id": tid, "status": "valid", "resolved_edition": ed, "intext_count": len(cits), "bibliography_count": len(be), "uncited_references": uc, "missing_from_bibliography": ml, "etal_edition_violations": el, "year_letter_mismatches": yl, "clean_bijection": not (uc or ml or el or yl)}


def _h_dedupe(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  raw = _cstr(d["records"], 32768)
  if raw is None:
    return _err(tid, "bad_record")
  cs = [c.strip() for c in raw.split(";")]
  if not cs or len(cs) > 50 or any(not c for c in cs):
    return _err(tid, "bad_record")
  recs, sids = [], set()
  for ch in cs:
    ps = [x.strip() for x in ch.split("|")]
    if len(ps) < 4 or len(ps) > 8:
      return _err(tid, "bad_record")
    ps += [""] * (8 - len(ps))
    rid, aus, ys, ti = ps[0], ps[1], ps[2], ps[3]
    vn, ds, is_, axs = ("" if x == "-" else x for x in ps[4:8])
    if not rid or not ti:
      return _err(tid, "bad_record")
    if rid in sids:
      return _err(tid, "dup_record_id")
    sids.add(rid)
    au = _auths(aus, "&")
    if not au:
      return _err(tid, "bad_record")
    yr = _yr(ys)
    if yr is None:
      return _err(tid, "bad_year")
    dn = ""
    if ds:
      dn = _doi(ds) or ""
      if not dn:
        return _err(tid, "bad_identifier")
    i13 = ""
    if is_:
      co = _strip_id(is_, ISBN_PFX)
      if len(co) == 10 and _chk10(co):
        i13 = _to13(co)
      elif len(co) == 13 and _chk13(co):
        i13 = co
      else:
        return _err(tid, "bad_identifier")
    af, ab = "", ""
    if axs:
      ax = _arxiv(axs)
      if ax is None:
        return _err(tid, "bad_identifier")
      af, ab = ax
    tn = " ".join(WORD_RE.findall(_fold(ti).lower()))
    if not tn:
      return _err(tid, "bad_record")
    recs.append({"id": rid, "au": aus, "y": yr, "t": ti, "v": vn, "doi": dn, "isbn": i13, "ax": af, "ab": ab, "tay": (au[0]["fn"], yr, tn)})
  n = len(recs)
  par = list(range(n))

  def _f(x: int) -> int:
    while par[x] != x:
      par[x] = par[par[x]]
      x = par[x]
    return x

  sk: dict[tuple[str, Any], int] = {}
  for i, r in enumerate(recs):
    for tg, vl in (("tay", r["tay"]), ("doi", r["doi"]), ("isbn", r["isbn"]), ("ax", r["ab"])):
      if not vl:
        continue
      k = (tg, vl)
      if k in sk:
        ra, rb = _f(sk[k]), _f(i)
        if ra != rb:
          if ra < rb:
            par[rb] = ra
          else:
            par[ra] = rb
      else:
        sk[k] = i
  grps: dict[int, list[int]] = {}
  for i in range(n):
    grps.setdefault(_f(i), []).append(i)
  mg, dg = [], []
  for rt in sorted(grps):
    g = [recs[i] for i in grps[rt]]
    if len(g) > 1:
      dg.append([x["id"] for x in g])
    dv = next((x["doi"] for x in g if x["doi"]), "")
    iv = next((x["isbn"] for x in g if x["isbn"]), "")
    av = max((x["ax"] for x in g if x["ax"]), key=lambda s: int(s.split("v", 1)[1]) if "v" in s else 0, default="")
    mg.append({"id": g[0]["id"], "authors": max((x["au"] for x in g), key=len), "year": g[0]["y"], "title": max((x["t"] for x in g), key=len), "venue": max((x["v"] for x in g), key=len), "doi": f"https://doi.org/{dv}" if dv else "", "isbn": iv, "arxiv": av})
  return {"task_id": tid, "status": "valid", "original_count": n, "unique_count": len(mg), "duplicate_groups": dg, "merged_entries": mg}


def _scan_bib(raw: str) -> tuple[list[dict[str, Any]] | None, str | None]:
  dp = 0
  for ch in raw:
    dp += 1 if ch == "{" else (-1 if ch == "}" else 0)
    if dp < 0:
      return None, "unbalanced_braces"
  if dp != 0:
    return None, "unbalanced_braces"
  ens, i, n = [], 0, len(raw)
  while i < n:
    while i < n and raw[i].isspace():
      i += 1
    if i >= n:
      break
    if raw[i] != "@":
      return None, "bad_bibtex"
    i += 1
    t0 = i
    while i < n and raw[i].isalpha():
      i += 1
    et = raw[t0:i].lower()
    if et not in BREQ:
      return None, "bad_bibtex"
    while i < n and raw[i].isspace():
      i += 1
    if i >= n or raw[i] != "{":
      return None, "bad_bibtex"
    sb, d, i = i + 1, 1, i + 1
    while i < n and d > 0:
      d += 1 if raw[i] == "{" else (-1 if raw[i] == "}" else 0)
      i += 1
    if d != 0:
      return None, "unbalanced_braces"
    bd = raw[sb : i - 1].strip()
    if "," not in bd:
      return None, "bad_bibtex"
    ck, rs = bd.split(",", 1)
    ck = ck.strip()
    if not ck or any(c.isspace() for c in ck):
      return None, "bad_bibtex"
    fl, j, m = {}, 0, len(rs)
    while j < m:
      while j < m and (rs[j].isspace() or rs[j] == ","):
        j += 1
      if j >= m:
        break
      k0 = j
      while j < m and (rs[j].isalnum() or rs[j] in ("_", "-")):
        j += 1
      fn = rs[k0:j].lower()
      while j < m and rs[j].isspace():
        j += 1
      if not fn or j >= m or rs[j] != "=":
        return None, "bad_bibtex"
      j += 1
      while j < m and rs[j].isspace():
        j += 1
      if j >= m:
        return None, "bad_bibtex"
      if rs[j] == "{":
        bdp, j, v0 = 1, j + 1, j + 1
        while j < m and bdp > 0:
          bdp += 1 if rs[j] == "{" else (-1 if rs[j] == "}" else 0)
          j += 1
        if bdp != 0:
          return None, "unbalanced_braces"
        fv = rs[v0 : j - 1].strip()
      elif rs[j] == '"':
        j += 1
        v0 = j
        while j < m and rs[j] != '"':
          j += 1
        if j >= m:
          return None, "bad_bibtex"
        fv, j = rs[v0:j].strip(), j + 1
      else:
        v0 = j
        while j < m and rs[j] != ",":
          j += 1
        fv = rs[v0:j].strip()
        if not fv:
          return None, "bad_bibtex"
      fl[fn] = fv
    ens.append({"t": et, "k": ck, "f": fl})
  return (ens, None) if (1 <= len(ens) <= 5) else (None, "bad_bibtex")


def _h_bibtex(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  ed = _style(d["style"], CONV_ED)
  if ed is None:
    return _err(tid, "bad_style")
  rb = _cstr(d["bibtex"])
  if rb is None:
    return _err(tid, "bad_bibtex")
  ens, ec = _scan_bib(rb)
  if ec or not ens:
    return _err(tid, ec or "bad_bibtex")
  fd, sk = set(), set()
  for e in ens:
    if e["k"].lower() in sk:
      fd.add(f"duplicate_key:{e['k']}")
    sk.add(e["k"].lower())
    fl = e["f"]
    for rf in BREQ[e["t"]]:
      if not fl.get(rf, "").strip():
        fd.add(f"missing_required_field:{rf}")
    if fl.get("author") and (";" in fl["author"] or "&" in fl["author"]):
      fd.add("bad_author_separator")
    if fl.get("pages") and DASH1_RE.fullmatch(fl["pages"].strip()):
      fd.add("single_dash_pages")
    if fl.get("year") and _yr(fl["year"]) is None:
      fd.add("non_numeric_year")
  e0 = ens[0]
  pf = e0["f"]
  ra = pf.get("author", "")
  au = _auths(ra, ";" if ";" in ra else ("&" if "&" in ra else "and")) if ra else None
  if not au:
    au = [{"f": "Unknown", "g": "", "fn": "unknown", "is": "", "it": "", "ia": "", "io": ""}]
  yi = _yr(pf.get("year", ""))
  ti = pf.get("title", "Untitled") or "Untitled"
  vn = pf.get("journal") or pf.get("booktitle") or pf.get("publisher") or "Unknown"
  vol, iss, pg = pf.get("volume", ""), pf.get("number", ""), pf.get("pages", "").replace("--", "-")
  dn = (_doi(pf["doi"]) or "") if pf.get("doi") else ""
  ris = [f"TY  - {B2R[e0['t']]}"] + [f"AU  - {a['f']}, {a['g']}" if a["g"] else f"AU  - {a['f']}" for a in au]
  if yi is not None:
    ris.append(f"PY  - {yi}")
  ris.append(f"TI  - {ti}")
  ris.append(f"{'PB' if e0['t'] == 'book' else ('T2' if e0['t'] == 'inproceedings' else 'JO')}  - {vn}")
  if vol:
    ris.append(f"VL  - {vol}")
  if iss:
    ris.append(f"IS  - {iss}")
  if pg:
    if "-" in pg:
      sp, ep = (x.strip() for x in pg.split("-", 1))
      if sp:
        ris.append(f"SP  - {sp}")
      if ep:
        ris.append(f"EP  - {ep}")
    else:
      ris.append(f"SP  - {pg}")
  if dn:
    ris.append(f"DO  - {dn}")
  ris.append("ER  - ")
  fl = sorted(fd)
  rec = {"au": au, "y": yi or 0, "t": ti, "v": vn, "vol": vol, "iss": iss, "pg": pg, "doi": dn}
  csl = {"id": e0["k"], "type": B2C[e0["t"]], "author": [{"family": a["f"], "given": a["g"]} for a in au], "title": ti, "container_title": vn, "issued_year": yi, "volume": vol, "issue": iss, "page": pg, "doi": dn}
  return {"task_id": tid, "status": "valid", "resolved_edition": ed, "entry_count": len(ens), "lint_pass": not fl, "lint_findings": fl, "csl_entry": csl, "ris_record": ris, "formatted_citation": _fmt(rec, ed, str(yi) if yi is not None else "n.d.", num=1)}


def _h_ris(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  ed = _style(d["style"], CONV_ED)
  if ed is None:
    return _err(tid, "bad_style")
  raw_ris = d["ris_text"]
  if type(raw_ris) is str and raw_ris.endswith("ER  - "):
    raw_ris = raw_ris[:-1]
  rr = _cstr(raw_ris)
  if rr is None:
    return _err(tid, "bad_ris")
  sg = [s.strip() for s in rr.split("|")]
  if len(sg) < 3 or any(not s for s in sg):
    return _err(tid, "bad_ris")
  ps = []
  for s in sg:
    m = RIS_RE.fullmatch(s)
    if not m or m.group(1) not in RIS_OK:
      return _err(tid, "bad_ris")
    ps.append((m.group(1), m.group(2).strip()))
  if ps[0][0] != "TY" or ps[0][1] not in R2B or ps[-1][0] != "ER" or ps[-1][1] != "":
    return _err(tid, "bad_ris")
  rt, ra, kv = ps[0][1], [], {}
  for tg, vl in ps[1:-1]:
    if tg in ("TY", "ER") or not vl:
      return _err(tid, "bad_ris")
    if tg == "AU":
      ra.append(vl)
    else:
      kv[tg] = vl
  if not ra or "TI" not in kv or "PY" not in kv:
    return _err(tid, "bad_ris")
  yr = _yr(kv["PY"].split("/", 1)[0])
  if yr is None:
    return _err(tid, "bad_year")
  au = [_auth1(x) for x in ra]
  if any(a is None for a in au):
    return _err(tid, "bad_ris")
  vn = kv.get("PB", "") if rt == "BOOK" else (kv.get("JO") or kv.get("T2") or "")
  if not vn:
    return _err(tid, "bad_ris")
  vol, iss, sp, ep = kv.get("VL", ""), kv.get("IS", ""), kv.get("SP", ""), kv.get("EP", "")
  pgn, pgb = (f"{sp}-{ep}", f"{sp}--{ep}") if (sp and ep) else (sp, sp)
  dn = ""
  if "DO" in kv:
    dn = _doi(kv["DO"]) or ""
    if not dn:
      return _err(tid, "bad_ris")
  ck = _base_key(au, yr, kv["TI"])  # type: ignore[arg-type]
  if ck is None:
    return _err(tid, "bad_ris")
  vk = "publisher" if rt == "BOOK" else ("booktitle" if rt == "CONF" else "journal")
  ab = " and ".join(f"{a['f']}, {a['g']}" if a["g"] else a["f"] for a in au)  # type: ignore[index]
  bp = [f"author = {{{ab}}}", f"title = {{{kv['TI']}}}", f"{vk} = {{{vn}}}", f"year = {{{yr}}}"] + [f"{k} = {{{v}}}" for k, v in (("volume", vol), ("number", iss), ("pages", pgb), ("doi", dn)) if v]
  rec = {"au": au, "y": yr, "t": kv["TI"], "v": vn, "vol": vol, "iss": iss, "pg": pgn, "doi": dn}
  return {"task_id": tid, "status": "valid", "resolved_edition": ed, "ris_type": rt, "citekey": ck, "bibtex": f"@{R2B[rt]}{{{ck}, " + ", ".join(bp) + "}", "formatted_citation": _fmt(rec, ed, str(yr), num=1)}


def _id_res(tid: str, k: str, ok: bool, chk: bool | None, norm: str | None, conv: str | None = None) -> dict[str, Any]:
  return {"task_id": tid, "status": "valid", "id_type": k, "valid": ok, "check_digit_ok": chk, "normalized": norm, "converted": conv}


def _h_id(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  it = _cstr(d["id_type"], 40)
  if it is None or it.lower() not in IDS:
    return _err(tid, "bad_id_type")
  raw = _cstr(d["identifier"], 200)
  if raw is None:
    return _err(tid, "bad_identifier")
  k = it.lower()
  if k == "auto":
    lo = raw.lower()
    if lo.startswith(("10.",) + DOI_PFX):
      k = "doi"
    elif lo.startswith(OR_PFX):
      k = "orcid"
    elif lo.startswith(AX_PFX) or AX_RE.fullmatch(raw):
      k = "arxiv"
    elif lo.startswith("issn"):
      k = "issn"
    else:
      c = _strip_id(raw, ISBN_PFX)
      if len(c) == 16 and _dig(c[:15]) and (c[15] == "X" or "0" <= c[15] <= "9") and c.startswith("000"):
        k = "orcid"
      elif len(c) == 13 and _dig(c) and c[:3] in ("978", "979"):
        k = "isbn-13"
      elif len(c) == 10 and _dig(c[:9]) and (c[9] == "X" or "0" <= c[9] <= "9"):
        k = "isbn-10"
      elif len(c) == 8 and _dig(c[:7]) and (c[7] == "X" or "0" <= c[7] <= "9"):
        k = "issn"
      else:
        return _err(tid, "unrecognized_id")
  if k == "doi":
    dn = _doi(raw)
    return _id_res(tid, "doi", dn is not None, None, f"https://doi.org/{dn}" if dn else None)
  if k == "arxiv":
    ax = _arxiv(raw)
    return _id_res(tid, "arxiv", ax is not None, None, f"arXiv:{ax[0]}" if ax else None)
  if k == "isbn-10":
    c = _strip_id(raw, ISBN_PFX)
    ok = _chk10(c)
    return _id_res(tid, "isbn-10", ok, ok, c if ok else None, _to13(c) if ok else None)
  if k == "isbn-13":
    c = _strip_id(raw, ISBN_PFX)
    ok = _chk13(c)
    return _id_res(tid, "isbn-13", ok, ok, c if ok else None, _to10(c) if ok else None)
  if k == "issn":
    c = _strip_id(raw, ("issn:", "issn"))
    ok = _chk_issn(c)
    return _id_res(tid, "issn", ok, ok, f"{c[:4]}-{c[4:]}" if ok else None)
  c = _strip_id(raw, OR_PFX)
  ok = _chk_orcid(c)
  return _id_res(tid, "orcid", ok, ok, f"https://orcid.org/{c[0:4]}-{c[4:8]}-{c[8:12]}-{c[12:16]}" if ok else None)


def _h_citekey(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  re_s = _cstr(d["entries"])
  if re_s is None:
    return _err(tid, "bad_entry")
  used: set[str] = set()
  ex = d.get("existing_keys")
  if ex is not None:
    if type(ex) is not str or len(ex) > 8192 or any(ord(c) < 32 or ord(c) == 127 for c in ex):
      return _err(tid, "bad_existing_keys")
    if ex:
      if ex != ex.strip():
        return _err(tid, "bad_existing_keys")
      for k in (p.strip() for p in ex.split(";")):
        if not k or any(c.isspace() for c in k):
          return _err(tid, "bad_existing_keys")
        used.add(k.lower())
  cs = [p.strip() for p in re_s.split(";")]
  if not cs or len(cs) > 50 or any(not p for p in cs):
    return _err(tid, "bad_entry")
  ks, cols = [], 0
  for ch in cs:
    ps = [c.strip() for c in ch.split("|")]
    if len(ps) != 3:
      return _err(tid, "bad_entry")
    au = _auths(ps[0], "&")
    if not au or not ps[2]:
      return _err(tid, "bad_entry")
    yr = _yr(ps[1])
    if yr is None:
      return _err(tid, "bad_year")
    b = _base_key(au, yr, ps[2])
    if b is None:
      return _err(tid, "bad_entry")
    if b not in used:
      used.add(b)
      ks.append(b)
    else:
      cols += 1
      ch_k = next((b + s for s in AZ if b + s not in used), None)
      if ch_k is None:
        return _err(tid, "too_many_collisions")
      used.add(ch_k)
      ks.append(ch_k)
  return {"task_id": tid, "status": "valid", "entry_count": len(ks), "collision_count": cols, "keys": ks}


HANDLERS = {
  "acad-bib-add-reference": _h_add,
  "acad-bib-format-list": _h_fmt_list,
  "acad-bib-intext-audit": _h_audit,
  "acad-bib-dedupe-merge": _h_dedupe,
  "acad-bib-bibtex-lint-convert": _h_bibtex,
  "acad-bib-ris-convert": _h_ris,
  "acad-bib-doi-isbn-validate": _h_id,
  "acad-bib-citekey-generate": _h_citekey,
}


def _env(tid: str, payload: Any) -> dict[str, Any] | None:
  if payload is None:
    return _miss(tid, list(REQ_FIELDS[tid]))
  if type(payload) is not dict or not set(payload.keys()).issubset(ALLOWED_FIELDS[tid]):
    return _err(tid, "bad_shape")
  m = [k for k in REQ_FIELDS[tid] if k not in payload or payload[k] is None]
  return _miss(tid, m) if m else None


def render(text: str) -> str:
  obj = _loads(text.strip())
  if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
    raise ValueError("renderer input must contain only workflow and fields")
  wf = obj["workflow"]
  if type(wf) is not str or wf not in HANDLERS:
    raise ValueError("unknown or missing workflow")
  pre = _env(wf, obj["fields"])
  out = pre if pre is not None else HANDLERS[wf](wf, obj["fields"])
  return json.dumps(out, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
  ap = argparse.ArgumentParser()
  ap.add_argument("--input", dest="input_path", default=None)
  args = ap.parse_args(argv)
  raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
  try:
    sys.stdout.write(render(raw) + "\n")
    return 0
  except Exception as exc:
    sys.stderr.write(f"ERROR: {exc}\n")
    return 1


if __name__ == "__main__":
  raise SystemExit(main())
