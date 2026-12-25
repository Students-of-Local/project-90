#!/usr/bin/env python3
"""Clean-room independent verifier for academic-bibliography-manage."""
from __future__ import annotations

import argparse
from collections import deque
import json
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata

TITLE_TO_TASK: dict[str, str] = {
  "Add new academic reference into style-sorted or numbered bibliography": "acad-bib-add-reference",
  "Format and sort multi-entry academic reference list with edition rules": "acad-bib-format-list",
  "Audit 1-to-1 bijection between essay in-text citations and reference list": "acad-bib-intext-audit",
  "Deduplicate academic reference library and merge metadata losslessly": "acad-bib-dedupe-merge",
  "Parse and lint BibTeX entry and convert to CSL, RIS, and formatted citation": "acad-bib-bibtex-lint-convert",
  "Parse pipe-delimited RIS record and convert to BibTeX and formatted citation": "acad-bib-ris-convert",
  "Validate and normalize academic DOI, ISBN, ISSN, ORCID, or arXiv identifier": "acad-bib-doi-isbn-validate",
  "Generate deterministic collision-free BibTeX and Zotero citation keys": "acad-bib-citekey-generate",
}
MEMO_PFX = ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:")
ED_MAP = {
  "apa": "apa-7", "apa-7": "apa-7", "apa-6": "apa-6", "mla": "mla-9", "mla-9": "mla-9",
  "chicago": "chicago-18-nb", "chicago-18-nb": "chicago-18-nb", "ieee": "ieee-2023",
  "ieee-2023": "ieee-2023", "ama": "ama-11", "ama-11": "ama-11", "harvard": "harvard-12", "harvard-12": "harvard-12",
}
ED_LIST = {"apa-7", "mla-9", "chicago-18-nb", "ieee-2023", "ama-11", "harvard-12"}
ED_AUDIT = ED_LIST | {"apa-6"}
ED_CONV = {"apa-7", "mla-9", "chicago-18-nb", "ieee-2023"}
ED_NUM = {"ieee-2023", "ama-11"}
KEY_STOP = {"a", "an", "the", "of", "in", "on", "for", "to", "and", "at", "by", "with", "from"}
VALID_RIS = {"TY", "AU", "PY", "TI", "JO", "T2", "VL", "IS", "SP", "EP", "DO", "PB", "ER"}
RIS_BIB = {"JOUR": "article", "BOOK": "book", "CONF": "inproceedings"}
BIB_CSL = {"article": "article-journal", "book": "book", "inproceedings": "paper-conference"}
BIB_RIS = {"article": "JOUR", "book": "BOOK", "inproceedings": "CONF"}
BIB_REQ = {"article": ("author", "title", "journal", "year"), "book": ("author", "title", "publisher", "year"), "inproceedings": ("author", "title", "booktitle", "year")}
ID_KINDS = {"doi", "isbn-10", "isbn-13", "issn", "orcid", "arxiv", "auto"}
MANDATORY = {
  "acad-bib-add-reference": ("style", "existing_entries", "new_entry"),
  "acad-bib-format-list": ("style", "entries"),
  "acad-bib-intext-audit": ("style", "intext_citations", "bibliography"),
  "acad-bib-dedupe-merge": ("records",),
  "acad-bib-bibtex-lint-convert": ("bibtex", "style"),
  "acad-bib-ris-convert": ("ris_text", "style"),
  "acad-bib-doi-isbn-validate": ("id_type", "identifier"),
  "acad-bib-citekey-generate": ("entries",),
}
PERMITTED = {
  "acad-bib-add-reference": {"style", "existing_entries", "new_entry", "insert_index"},
  "acad-bib-format-list": {"style", "entries", "use_3em_dash"},
  "acad-bib-intext-audit": {"style", "intext_citations", "bibliography"},
  "acad-bib-dedupe-merge": {"records"},
  "acad-bib-bibtex-lint-convert": {"bibtex", "style"},
  "acad-bib-ris-convert": {"ris_text", "style"},
  "acad-bib-doi-isbn-validate": {"id_type", "identifier"},
  "acad-bib-citekey-generate": {"entries", "existing_keys"},
}
LETTERS = "abcdefghijklmnopqrstuvwxyz"


class AuthorInfo:
  __slots__ = ("sur", "giv", "nsur", "sp_i", "cp_i", "am_i", "sr_i")

  def __init__(self, sur: str, giv: str, nsur: str, sp_i: str, cp_i: str, am_i: str, sr_i: str) -> None:
    self.sur, self.giv, self.nsur, self.sp_i, self.cp_i, self.am_i, self.sr_i = sur, giv, nsur, sp_i, cp_i, am_i, sr_i


class RefItem:
  __slots__ = ("authors", "year", "title", "venue", "vol", "iss", "pg", "doi")

  def __init__(self, authors: tuple[AuthorInfo, ...], year: int, title: str, venue: str, vol: str, iss: str, pg: str, doi: str) -> None:
    self.authors, self.year, self.title, self.venue, self.vol, self.iss, self.pg, self.doi = authors, year, title, venue, vol, iss, pg, doi


def _strict_pairs(kv: list[tuple[str, Any]]) -> dict[str, Any]:
  mp: dict[str, Any] = {}
  for k, v in kv:
    if k in mp:
      raise ValueError("repeated json key")
    mp[k] = v
  return mp


def _no_nf(lit: str) -> Any:
  raise ValueError("nonfinite:" + lit)


def _decode(blob: str) -> Any:
  return json.loads(blob, object_pairs_hook=_strict_pairs, parse_constant=_no_nf)


def _same(a: Any, b: Any) -> bool:
  if type(a) is not type(b):
    return False
  if isinstance(a, dict):
    return len(a) == len(b) and all(k in b and _same(v, b[k]) for k, v in a.items())
  if isinstance(a, list):
    return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
  return a == b


def _num_str(tok: str) -> bool:
  if not tok:
    return False
  for ch in tok:
    if ch < "0" or ch > "9":
      return False
  return True


def _diac(src: str) -> str:
  buf = []
  for ch in unicodedata.normalize("NFKD", src):
    if not unicodedata.combining(ch):
      buf.append(ch)
  return "".join(buf)


def _vtext(cand: Any, lim: int = 16384) -> str | None:
  if type(cand) is not str or not cand or len(cand) > lim or cand != cand.strip():
    return None
  for ch in cand:
    if ord(ch) < 32 or ord(ch) == 127:
      return None
  return cand


def _year4(txt: str) -> int | None:
  t = txt.strip()
  if len(t) != 4 or not _num_str(t):
    return None
  n = int(t)
  return None if (n < 1450 or n > 2100) else n


def _cdoi(raw: str) -> str | None:
  c = raw.strip()
  if not c:
    return None
  lo = c.lower()
  for px in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
    if lo.startswith(px):
      c = c[len(px):].strip()
      break
  return c.lower() if re.fullmatch(r"10\.[0-9]{4,9}/[^\s]+", c) else None


def _one_auth(frag: str) -> AuthorInfo | None:
  pc = frag.strip()
  if not pc:
    return None
  if "," in pc:
    s, g = pc.split(",", 1)
    s, g = s.strip(), g.strip()
    if not s or not g:
      return None
  else:
    ts = pc.split()
    s, g = (ts[0], "") if len(ts) == 1 else (ts[-1], " ".join(ts[:-1]))
  ns = "".join(c for c in _diac(s).lower() if "a" <= c <= "z")
  if not ns:
    return None
  ws = re.findall(r"[A-Za-z]+", _diac(g))
  return AuthorInfo(s, g, ns, " ".join(w[0].upper() + "." for w in ws), "".join(w[0].upper() + "." for w in ws), "".join(w[0].upper() for w in ws), "".join(w[0].lower() for w in ws))


def _split_auths(raw: str, sep: str = "&") -> tuple[AuthorInfo, ...] | None:
  segs = re.split(r"\s+and\s+", raw.strip(), flags=re.I) if sep == "and" else raw.split(sep)
  res = []
  for sg in segs:
    ai = _one_auth(sg)
    if ai is None:
      return None
    res.append(ai)
  return tuple(res) if res else None


def _ftitle(t: str) -> str:
  ts = re.findall(r"[a-z0-9]+", _diac(t).lower())
  return " ".join(ts[1:]) if (len(ts) > 1 and ts[0] in ("a", "an", "the")) else " ".join(ts)


def _dot(s: str) -> str:
  return s if (s.endswith(".") or s.endswith("!") or s.endswith("?")) else (s + ".")


def _v10(c: str) -> bool:
  if len(c) != 10 or not _num_str(c[:9]) or (c[9] != "X" and (c[9] < "0" or c[9] > "9")):
    return False
  acc = 0
  for w, ch in zip((10, 9, 8, 7, 6, 5, 4, 3, 2, 1), c):
    acc += w * (10 if ch == "X" else int(ch))
  return (acc % 11) == 0


def _c10_13(c10: str) -> str:
  st = "978" + c10[:9]
  acc = 0
  for w, ch in zip((1, 3, 1, 3, 1, 3, 1, 3, 1, 3, 1, 3), st):
    acc += w * int(ch)
  return f"{st}{(10 - (acc % 10)) % 10}"


def _v13(c: str) -> bool:
  if len(c) != 13 or not _num_str(c) or not (c.startswith("978") or c.startswith("979")):
    return False
  acc = 0
  for w, ch in zip((1, 3, 1, 3, 1, 3, 1, 3, 1, 3, 1, 3, 1), c):
    acc += w * int(ch)
  return (acc % 10) == 0


def _c13_10(c13: str) -> str | None:
  if not c13.startswith("978"):
    return None
  nine = c13[3:12]
  acc = 0
  for w, ch in zip((10, 9, 8, 7, 6, 5, 4, 3, 2), nine):
    acc += w * int(ch)
  rem = (11 - (acc % 11)) % 11
  return nine + ("X" if rem == 10 else str(rem))


def _vissn(c: str) -> bool:
  if len(c) != 8 or not _num_str(c[:7]) or (c[7] != "X" and (c[7] < "0" or c[7] > "9")):
    return False
  acc = 0
  for w, ch in zip((8, 7, 6, 5, 4, 3, 2, 1), c):
    acc += w * (10 if ch == "X" else int(ch))
  return (acc % 11) == 0


def _vorcid(c: str) -> bool:
  if len(c) != 16 or not _num_str(c[:15]) or (c[15] != "X" and (c[15] < "0" or c[15] > "9")):
    return False
  acc = 0
  for i in range(15):
    acc = ((acc + int(c[i])) * 2) % 11
  cn = (12 - acc) % 11
  return c[15] == ("X" if cn == 10 else str(cn))


def _carxiv(raw: str) -> tuple[str, str] | None:
  s = raw.strip()
  lo = s.lower()
  for px in ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "arxiv:"):
    if lo.startswith(px):
      s = s[len(px):].strip()
      break
  h = re.fullmatch(r"([0-9]{2})([0-9]{2})\.([0-9]{4,5})(v[1-9][0-9]*)?", s, flags=re.I)
  if h is None or not (1 <= int(h.group(2)) <= 12):
    return None
  st = f"{h.group(1)}{h.group(2)}.{h.group(3)}"
  return st + (h.group(4) or "").lower(), st


def _compact(raw: str, pfxs: tuple[str, ...]) -> str:
  t = raw.strip()
  lo = t.lower()
  for px in pfxs:
    if lo.startswith(px):
      t = t[len(px):].strip()
      break
  return "".join(c.upper() for c in t if c != "-" and c != " ")


def _ckey_base(au: tuple[AuthorInfo, ...], yr: int, ti: str) -> str | None:
  ts = re.findall(r"[a-z0-9]+", _diac(ti).lower())
  if not ts:
    return None
  w = ts[0]
  for x in ts:
    if x not in KEY_STOP:
      w = x
      break
  return f"{au[0].nsur}{yr}{w}"


class BibliographyAuditor:
  def inv(self, tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}

  def need(self, tid: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(miss))}

  def ed(self, raw: Any, pool: set[str]) -> str | None:
    t = _vtext(raw, 40)
    if t is None:
      return None
    r = ED_MAP.get(t.lower())
    return r if (r is not None and r in pool) else None

  def parse_entry(self, line: str) -> tuple[RefItem | None, str | None]:
    cs = [c.strip() for c in line.split("|")]
    if len(cs) < 4 or len(cs) > 8:
      return None, "bad_entry"
    pd = cs + [""] * (8 - len(cs))
    au = _split_auths(pd[0], "&")
    if au is None or not pd[2] or not pd[3]:
      return None, "bad_entry"
    yr = _year4(pd[1])
    if yr is None:
      return None, "bad_year"
    dc = ""
    if pd[7]:
      dc = _cdoi(pd[7]) or ""
      if not dc:
        return None, "bad_entry"
    return RefItem(au, yr, pd[2], pd[3], pd[4], pd[5], pd[6], dc), None

  def fmt_cit(self, it: RefItem, ed: str, yt: str, seq: int = 1, em: bool = False) -> str:
    au, art = it.authors, bool(it.vol or it.pg)
    if ed == "apa-7":
      ls = [f"{a.sur}, {a.sp_i}" if a.sp_i else a.sur for a in au]
      ao = ls[0] if len(ls) == 1 else (", ".join(ls[:-1]) + ", & " + ls[-1] if len(ls) <= 20 else ", ".join(ls[:19]) + ", ... " + ls[-1])
      if art:
        vc = it.venue
        if it.vol:
          vc += f", {it.vol}({it.iss})" if it.iss else f", {it.vol}"
        if it.pg:
          vc += f", {it.pg}"
        vc += "."
      else:
        vc = _dot(it.venue)
      return f"{ao} ({yt}). {_dot(it.title)} {vc}" + (f" https://doi.org/{it.doi}" if it.doi else "")
    if ed == "mla-9":
      fa = f"{au[0].sur}, {au[0].giv}" if au[0].giv else au[0].sur
      ao = _dot(fa) if len(au) == 1 else (_dot(f"{fa}, and {f'{au[1].giv} {au[1].sur}'.strip()}") if len(au) == 2 else f"{fa}, et al.")
      if art:
        sg = [it.venue]
        if it.vol:
          sg.append(f"vol. {it.vol}")
        if it.iss:
          sg.append(f"no. {it.iss}")
        sg.append(yt)
        if it.pg:
          sg.append(f"pp. {it.pg}")
        bd = f'"{_dot(it.title)}" ' + ", ".join(sg) + "."
      else:
        bd = f"{_dot(it.title)} {it.venue}, {yt}."
      return f"{ao} {bd}" + (f" https://doi.org/{it.doi}." if it.doi else "")
    if ed == "chicago-18-nb":
      if em:
        ao = "---."
      else:
        fa = f"{au[0].sur}, {au[0].giv}" if au[0].giv else au[0].sur
        if len(au) == 1:
          ao = _dot(fa)
        elif len(au) <= 6:
          ot = [f"{a.giv} {a.sur}".strip() for a in au[1:]]
          ao = _dot(f"{fa}, and {ot[0]}" if len(ot) == 1 else f"{fa}, {', '.join(ot[:-1])}, and {ot[-1]}")
        else:
          ao = f"{fa}, {', '.join(f'{a.giv} {a.sur}'.strip() for a in au[1:3])}, et al."
      if art:
        vp = f"{it.venue} {it.vol}" if it.vol else it.venue
        if it.iss:
          vp += f", no. {it.iss}"
        vp += f" ({yt})" + (f": {it.pg}" if it.pg else "")
        bd = f'"{_dot(it.title)}" {vp}.'
      else:
        bd = f"{_dot(it.title)} {it.venue}, {yt}."
      return f"{ao} {bd}" + (f" https://doi.org/{it.doi}." if it.doi else "")
    if ed == "harvard-12":
      ls = [f"{a.sur}, {a.cp_i}" if a.cp_i else a.sur for a in au]
      ao = ls[0] if len(ls) == 1 else (f"{ls[0]} and {ls[1]}" if len(ls) == 2 else ", ".join(ls[:-1]) + " and " + ls[-1])
      if art:
        sg = [f"'{it.title}'", it.venue]
        if it.vol:
          sg.append(f"{it.vol}({it.iss})" if it.iss else it.vol)
        if it.pg:
          sg.append(f"pp. {it.pg}")
        bd = ", ".join(sg) + "."
      else:
        bd = f"{_dot(it.title)} {_dot(it.venue)}"
      return f"{ao} ({yt}) {bd}" + (f" Available at: https://doi.org/{it.doi}." if it.doi else "")
    if ed == "ieee-2023":
      ls = [f"{a.sp_i} {a.sur}".strip() for a in au]
      ao = ls[0] if len(ls) == 1 else (f"{ls[0]} and {ls[1]}" if len(ls) == 2 else (", ".join(ls[:-1]) + ", and " + ls[-1] if len(ls) <= 6 else f"{ls[0]} et al."))
      if art:
        sg = [it.venue]
        if it.vol:
          sg.append(f"vol. {it.vol}")
        if it.iss:
          sg.append(f"no. {it.iss}")
        if it.pg:
          sg.append(f"pp. {it.pg}")
        sg.append(yt)
        bd = f'"{it.title}," ' + ", ".join(sg) + "."
      else:
        bd = f"{_dot(it.title)} {it.venue}, {yt}."
      return f"[{seq}] {ao}, {bd}" + (f" doi: {it.doi}." if it.doi else "")
    ls = [f"{a.sur} {a.am_i}".strip() for a in au]
    ao = (", ".join(ls) + ".") if len(ls) <= 6 else (", ".join(ls[:3]) + ", et al.")
    if art:
      vp = f"{yt};" + (f"{it.vol}({it.iss})" if (it.vol and it.iss) else it.vol) + (f":{it.pg}" if it.pg else "")
      bd = f"{_dot(it.title)} {it.venue}. {vp}."
    else:
      bd = f"{_dot(it.title)} {it.venue}; {yt}."
    return f"{seq}. {ao} {bd}" + (f" doi:{it.doi}" if it.doi else "")

  def arrange(self, items: list[RefItem], ed: str, dash_opt: bool = False) -> tuple[list[str], list[str], bool, list[int]]:
    if ed in ED_NUM:
      return [self.fmt_cit(it, ed, str(it.year), seq=pos) for pos, it in enumerate(items, 1)], [], False, list(range(len(items)))
    orded = sorted(enumerate(items), key=lambda pr: (tuple((a.nsur, a.sr_i) for a in pr[1].authors), pr[1].year, _ftitle(pr[1].title), pr[0]))
    frq: dict[Any, int] = {}
    for _, ob in orded:
      k = (tuple((a.nsur, a.sr_i) for a in ob.authors), ob.year)
      frq[k] = frq.get(k, 0) + 1
    cur: dict[Any, int] = {}
    dis, out, om, dap, lsolo = [], [], [], False, None
    for oi, ob in orded:
      ak = tuple((a.nsur, a.sr_i) for a in ob.authors)
      gk = (ak, ob.year)
      if frq[gk] > 1:
        sl = cur.get(gk, 0)
        cur[gk] = sl + 1
        yl = f"{ob.year}{LETTERS[sl]}"
        dis.append(yl)
      else:
        yl = str(ob.year)
      dd = dash_opt and ed == "chicago-18-nb" and len(ob.authors) == 1 and lsolo == ak
      if dd:
        dap = True
      out.append(self.fmt_cit(ob, ed, yl, em=dd))
      om.append(oi)
      lsolo = ak if len(ob.authors) == 1 else None
    dis.sort()
    return out, dis, dap, om

  def v_add(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ed = self.ed(p["style"], ED_LIST)
    if ed is None:
      return self.inv(tid, "bad_style")
    ex, nw = _vtext(p["existing_entries"]), _vtext(p["new_entry"], 2048)
    if ex is None or nw is None or ";" in nw:
      return self.inv(tid, "bad_entry")
    sg = [s.strip() for s in ex.split(";")]
    if not sg or len(sg) > 50 or any(not s for s in sg):
      return self.inv(tid, "bad_entry")
    exs = []
    for s in sg:
      it, ec = self.parse_entry(s)
      if ec is not None or it is None:
        return self.inv(tid, ec or "bad_entry")
      exs.append(it)
    ad, nec = self.parse_entry(nw)
    if nec is not None or ad is None:
      return self.inv(tid, nec or "bad_entry")
    ir, ip = p.get("insert_index"), None
    if ir is not None:
      if type(ir) is not int or ir < 1 or ir > len(exs) + 1:
        return self.inv(tid, "bad_index")
      ip = ir
    asig = (tuple((a.nsur, a.sr_i) for a in ad.authors), ad.year, _ftitle(ad.title))
    for it in exs:
      if (tuple((a.nsur, a.sr_i) for a in it.authors), it.year, _ftitle(it.title)) == asig:
        return self.inv(tid, "duplicate_entry")
    if ed in ED_NUM:
      i0 = (ip - 1) if ip is not None else len(exs)
      ol, ds, _, _ = self.arrange(exs[:i0] + [ad] + exs[i0:], ed)
      return {"task_id": tid, "status": "valid", "resolved_edition": ed, "order_mode": "numbered", "inserted_position": i0 + 1, "disambiguated_years": ds, "entry_count": len(ol), "entries": ol}
    cmb = exs + [ad]
    gc: dict[Any, int] = {}
    for it in cmb:
      gk = (tuple((a.nsur, a.sr_i) for a in it.authors), it.year)
      gc[gk] = gc.get(gk, 0) + 1
      if gc[gk] > 26:
        return self.inv(tid, "bad_entry")
    ol, ds, _, om = self.arrange(cmb, ed)
    return {"task_id": tid, "status": "valid", "resolved_edition": ed, "order_mode": "alphabetical", "inserted_position": om.index(len(exs)) + 1, "disambiguated_years": ds, "entry_count": len(ol), "entries": ol}

  def v_fmt(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ed = self.ed(p["style"], ED_LIST)
    if ed is None:
      return self.inv(tid, "bad_style")
    et = _vtext(p["entries"])
    if et is None:
      return self.inv(tid, "bad_entry")
    rf = p.get("use_3em_dash")
    if rf is not None and type(rf) is not bool:
      return self.inv(tid, "bad_flag")
    sg = [s.strip() for s in et.split(";")]
    if not sg or len(sg) > 50 or any(not s for s in sg):
      return self.inv(tid, "bad_entry")
    its, gc = [], {}
    for s in sg:
      it, ec = self.parse_entry(s)
      if ec is not None or it is None:
        return self.inv(tid, ec or "bad_entry")
      its.append(it)
      gk = (tuple((a.nsur, a.sr_i) for a in it.authors), it.year)
      gc[gk] = gc.get(gk, 0) + 1
      if gc[gk] > 26:
        return self.inv(tid, "bad_entry")
    ol, ds, ud, _ = self.arrange(its, ed, dash_opt=bool(rf))
    return {"task_id": tid, "status": "valid", "resolved_edition": ed, "order_mode": "numbered" if ed in ED_NUM else "alphabetical", "used_3em_dash": ud, "disambiguated_years": ds, "entry_count": len(ol), "entries": ol}

  def v_audit(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ed = self.ed(p["style"], ED_AUDIT)
    if ed is None:
      return self.inv(tid, "bad_style")
    itx, btx = _vtext(p["intext_citations"]), _vtext(p["bibliography"])
    if itx is None:
      return self.inv(tid, "bad_citation")
    if btx is None:
      return self.inv(tid, "bad_bibliography")
    isg, bsg = [s.strip() for s in itx.split(";")], [s.strip() for s in btx.split(";")]
    if not isg or len(isg) > 100 or any(not s for s in isg):
      return self.inv(tid, "bad_citation")
    if not bsg or len(bsg) > 100 or any(not s for s in bsg):
      return self.inv(tid, "bad_bibliography")
    if ed in ED_NUM:
      reg: dict[int, str] = {}
      for s in bsg:
        cs = [c.strip() for c in s.split("|")]
        if len(cs) != 3 or not _num_str(cs[0]) or not (1 <= int(cs[0]) <= 500):
          return self.inv(tid, "bad_bibliography")
        nm = int(cs[0])
        if nm in reg:
          return self.inv(tid, "dup_bib_entry")
        au, ym = _split_auths(cs[1], "&"), re.fullmatch(r"([0-9]{4})([a-z])?", cs[2])
        if au is None or ym is None or not (1450 <= int(ym.group(1)) <= 2100):
          return self.inv(tid, "bad_bibliography")
        reg[nm] = f"[{nm}] {au[0].sur}, {cs[2]}" if ed == "ieee-2023" else f"{nm}. {au[0].sur}, {cs[2]}"
      sn, ab = set(), set()
      for s in isg:
        t = s[1:-1].strip() if (s.startswith("[") and s.endswith("]")) else s
        if not _num_str(t) or not (1 <= int(t) <= 500):
          return self.inv(tid, "bad_citation")
        n = int(t)
        if n in reg:
          sn.add(n)
        else:
          ab.add(f"[{n}]" if ed == "ieee-2023" else str(n))
      uc, ms = sorted(v for k, v in reg.items() if k not in sn), sorted(ab)
      return {"task_id": tid, "status": "valid", "resolved_edition": ed, "intext_count": len(isg), "bibliography_count": len(reg), "uncited_references": uc, "missing_from_bibliography": ms, "etal_edition_violations": [], "year_letter_mismatches": [], "clean_bijection": not (uc or ms)}

    brs, dg = [], set()
    for s in bsg:
      cs = [c.strip() for c in s.split("|")]
      if len(cs) != 2:
        return self.inv(tid, "bad_bibliography")
      au, ym = _split_auths(cs[0], "&"), re.fullmatch(r"([0-9]{4})([a-z])?", cs[1])
      if au is None or ym is None or not (1450 <= int(ym.group(1)) <= 2100):
        return self.inv(tid, "bad_bibliography")
      st = tuple(a.nsur for a in au)
      if (st, cs[1]) in dg:
        return self.inv(tid, "dup_bib_entry")
      dg.add((st, cs[1]))
      brs.append((st, len(au), cs[1], ym.group(1), f"{au[0].sur}, {cs[1]}"))
    pcs = []
    for s in isg:
      if "," not in s:
        return self.inv(tid, "bad_citation")
      ap, yp = (x.strip() for x in s.rsplit(",", 1))
      ym = re.fullmatch(r"([0-9]{4})([a-z])?", yp)
      if ym is None or not (1450 <= int(ym.group(1)) <= 2100):
        return self.inv(tid, "bad_citation")
      he = bool(re.search(r"\bet\s+al\.?$", ap, flags=re.I))
      if he:
        ap = re.sub(r",?\s*\bet\s+al\.?$", "", ap, flags=re.I).strip()
      nr = [x.strip() for x in re.split(r"\s*&\s*|\s+and\s+|,", ap) if x.strip()] if ap else []
      nm = ["".join(c for c in _diac(x).lower() if "a" <= c <= "z") for x in nr]
      if not nm or any(not x for x in nm):
        return self.inv(tid, "bad_citation")
      pcs.append((s, tuple(nm), he, yp, ym.group(1)))
    ub, hc, ms, ls, es = set(), {}, set(), set(), set()
    for rc, sn, he, yl, by in pcs:
      p0 = sn[0]
      eh = [i for i, br in enumerate(brs) if br[0][0] == p0 and br[2] == yl]
      mi = eh[0] if len(eh) == 1 else next((i for i in eh if brs[i][0] == sn), eh[0] if eh else None)
      if mi is None:
        (ls if any(br[0][0] == p0 and br[3] == by for br in brs) else ms).add(rc)
        continue
      ub.add(mi)
      hc[mi] = hc.get(mi, 0) + 1
      ac, cn = brs[mi][1], hc[mi]
      me = (ac >= 3) if ed in ("apa-7", "mla-9") else (((ac >= 6) or (3 <= ac <= 5 and cn >= 2)) if ed == "apa-6" else (ac >= 4))
      if me and (not he or len(sn) != 1):
        es.add(f"{rc}: expected et al.")
      elif not me and he:
        es.add(f"{rc}: unexpected et al.")
    uc, ml, el, yml = sorted(br[4] for i, br in enumerate(brs) if i not in ub), sorted(ms), sorted(es), sorted(ls)
    return {"task_id": tid, "status": "valid", "resolved_edition": ed, "intext_count": len(pcs), "bibliography_count": len(brs), "uncited_references": uc, "missing_from_bibliography": ml, "etal_edition_violations": el, "year_letter_mismatches": yml, "clean_bijection": not (uc or ml or el or yml)}

  def v_dedupe(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    rt = _vtext(p["records"], 32768)
    if rt is None:
      return self.inv(tid, "bad_record")
    sg = [s.strip() for s in rt.split(";")]
    if not sg or len(sg) > 50 or any(not s for s in sg):
      return self.inv(tid, "bad_record")
    rows, seen = [], set()
    for s in sg:
      cs = [c.strip() for c in s.split("|")]
      if len(cs) < 4 or len(cs) > 8:
        return self.inv(tid, "bad_record")
      cs += [""] * (8 - len(cs))
      rid, aus, ys, ts = cs[0], cs[1], cs[2], cs[3]
      vs, ds, is_, axs = [("" if slot == "-" else slot) for slot in cs[4:8]]
      if not rid or not ts:
        return self.inv(tid, "bad_record")
      if rid in seen:
        return self.inv(tid, "dup_record_id")
      seen.add(rid)
      au = _split_auths(aus, "&")
      if au is None:
        return self.inv(tid, "bad_record")
      yr = _year4(ys)
      if yr is None:
        return self.inv(tid, "bad_year")
      dc = ""
      if ds:
        dc = _cdoi(ds) or ""
        if not dc:
          return self.inv(tid, "bad_identifier")
      ic = ""
      if is_:
        cp = _compact(is_, ("isbn-13:", "isbn-10:", "isbn13:", "isbn10:", "isbn:", "isbn-13", "isbn-10", "isbn"))
        if len(cp) == 10 and _v10(cp):
          ic = _c10_13(cp)
        elif len(cp) == 13 and _v13(cp):
          ic = cp
        else:
          return self.inv(tid, "bad_identifier")
      af, ast = "", ""
      if axs:
        ar = _carxiv(axs)
        if ar is None:
          return self.inv(tid, "bad_identifier")
        af, ast = ar
      tn = " ".join(re.findall(r"[a-z0-9]+", _diac(ts).lower()))
      if not tn:
        return self.inv(tid, "bad_record")
      rows.append({"id": rid, "au": aus, "y": yr, "t": ts, "v": vs, "doi": dc, "isbn": ic, "ax": af, "as": ast, "sig": (au[0].nsur, yr, tn)})
    cnt = len(rows)
    adj: list[set[int]] = [set() for _ in range(cnt)]
    bks: dict[tuple[str, Any], list[int]] = {}
    for i, r in enumerate(rows):
      for bk in [("tay", r["sig"])] + ([("doi", r["doi"])] if r["doi"] else []) + ([("isbn", r["isbn"])] if r["isbn"] else []) + ([("ax", r["as"])] if r["as"] else []):
        pr = bks.setdefault(bk, [])
        for pi in pr:
          adj[pi].add(i)
          adj[i].add(pi)
        pr.append(i)
    vis, ml, dl = [False] * cnt, [], []
    for st in range(cnt):
      if vis[st]:
        continue
      cp, q = [], deque([st])
      vis[st] = True
      while q:
        cu = q.popleft()
        cp.append(cu)
        for nx in adj[cu]:
          if not vis[nx]:
            vis[nx] = True
            q.append(nx)
      cp.sort()
      mb = [rows[i] for i in cp]
      if len(mb) >= 2:
        dl.append([m["id"] for m in mb])
      dv = next((m["doi"] for m in mb if m["doi"]), "")
      iv = next((m["isbn"] for m in mb if m["isbn"]), "")
      ab, av = "", -1
      for m in mb:
        if m["ax"]:
          vn = int(m["ax"].split("v", 1)[1]) if "v" in m["ax"] else 0
          if vn > av:
            av, ab = vn, m["ax"]
      ml.append({"id": mb[0]["id"], "authors": max((m["au"] for m in mb), key=len), "year": mb[0]["y"], "title": max((m["t"] for m in mb), key=len), "venue": max((m["v"] for m in mb), key=len), "doi": f"https://doi.org/{dv}" if dv else "", "isbn": iv, "arxiv": ab})
    return {"task_id": tid, "status": "valid", "original_count": cnt, "unique_count": len(ml), "duplicate_groups": dl, "merged_entries": ml}

  def _split_bib(self, src: str) -> tuple[list[tuple[str, str, dict[str, str]]] | None, str | None]:
    bal = 0
    for ch in src:
      if ch == "{":
        bal += 1
      elif ch == "}":
        bal -= 1
        if bal < 0:
          return None, "unbalanced_braces"
    if bal != 0:
      return None, "unbalanced_braces"
    out, pos, tot = [], 0, len(src)
    while pos < tot:
      while pos < tot and src[pos].isspace():
        pos += 1
      if pos >= tot:
        break
      mh = re.match(r"@([A-Za-z]+)\s*\{", src[pos:])
      if mh is None or mh.group(1).lower() not in BIB_REQ:
        return None, "bad_bibtex"
      kd = mh.group(1).lower()
      pos += mh.end()
      dp, bs = 1, pos
      while pos < tot and dp > 0:
        dp += 1 if src[pos] == "{" else (-1 if src[pos] == "}" else 0)
        pos += 1
      if dp != 0:
        return None, "unbalanced_braces"
      inn = src[bs : pos - 1].strip()
      ca = inn.find(",")
      if ca <= 0:
        return None, "bad_bibtex"
      ck = inn[:ca].strip()
      if not ck or any(c.isspace() for c in ck):
        return None, "bad_bibtex"
      rs, fd, kp = inn[ca + 1 :], {}, 0
      rl = len(rs)
      while kp < rl:
        while kp < rl and (rs[kp].isspace() or rs[kp] == ","):
          kp += 1
        if kp >= rl:
          break
        mf = re.match(r"([A-Za-z0-9_-]+)\s*=\s*", rs[kp:])
        if mf is None:
          return None, "bad_bibtex"
        fk = mf.group(1).lower()
        kp += mf.end()
        if kp >= rl:
          return None, "bad_bibtex"
        if rs[kp] == "{":
          bd, kp, vs = 1, kp + 1, kp + 1
          while kp < rl and bd > 0:
            bd += 1 if rs[kp] == "{" else (-1 if rs[kp] == "}" else 0)
            kp += 1
          if bd != 0:
            return None, "unbalanced_braces"
          vl = rs[vs : kp - 1].strip()
        elif rs[kp] == '"':
          eq = rs.find('"', kp + 1)
          if eq == -1:
            return None, "bad_bibtex"
          vl, kp = rs[kp + 1 : eq].strip(), eq + 1
        else:
          ec = rs.find(",", kp)
          vl = (rs[kp:] if ec == -1 else rs[kp:ec]).strip()
          if not vl:
            return None, "bad_bibtex"
          kp = rl if ec == -1 else ec
        fd[fk] = vl
      out.append((kd, ck, fd))
    return (out, None) if (1 <= len(out) <= 5) else (None, "bad_bibtex")

  def v_bib(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ed = self.ed(p["style"], ED_CONV)
    if ed is None:
      return self.inv(tid, "bad_style")
    bt = _vtext(p["bibtex"])
    if bt is None:
      return self.inv(tid, "bad_bibtex")
    ps, ec = self._split_bib(bt)
    if ec is not None or not ps:
      return self.inv(tid, ec or "bad_bibtex")
    iss, ks = set(), set()
    for kd, ck, fd in ps:
      if ck.lower() in ks:
        iss.add(f"duplicate_key:{ck}")
      ks.add(ck.lower())
      for rf in BIB_REQ[kd]:
        if not fd.get(rf, "").strip():
          iss.add(f"missing_required_field:{rf}")
      if fd.get("author") and (";" in fd["author"] or "&" in fd["author"]):
        iss.add("bad_author_separator")
      if fd.get("pages") and re.fullmatch(r"[0-9]+-[0-9]+", fd["pages"].strip()):
        iss.add("single_dash_pages")
      if fd.get("year") and _year4(fd["year"]) is None:
        iss.add("non_numeric_year")
    k0, key0, f0 = ps[0]
    ra = f0.get("author", "")
    au = _split_auths(ra, ";" if ";" in ra else ("&" if "&" in ra else "and")) if ra else None
    if au is None:
      au = (AuthorInfo("Unknown", "", "unknown", "", "", "", ""),)
    yn = _year4(f0.get("year", ""))
    t0 = f0.get("title") or "Untitled"
    v0 = f0.get("journal") or f0.get("booktitle") or f0.get("publisher") or "Unknown"
    vl0, is0, pg0 = f0.get("volume", ""), f0.get("number", ""), f0.get("pages", "").replace("--", "-")
    d0 = (_cdoi(f0["doi"]) or "") if f0.get("doi") else ""
    ris = [f"TY  - {BIB_RIS[k0]}"] + [f"AU  - {a.sur}, {a.giv}" if a.giv else f"AU  - {a.sur}" for a in au]
    if yn is not None:
      ris.append(f"PY  - {yn}")
    ris.append(f"TI  - {t0}")
    ris.append(f"{'PB' if k0 == 'book' else ('T2' if k0 == 'inproceedings' else 'JO')}  - {v0}")
    if vl0:
      ris.append(f"VL  - {vl0}")
    if is0:
      ris.append(f"IS  - {is0}")
    if pg0:
      if "-" in pg0:
        sp, ep = pg0.split("-", 1)
        if sp.strip():
          ris.append(f"SP  - {sp.strip()}")
        if ep.strip():
          ris.append(f"EP  - {ep.strip()}")
      else:
        ris.append(f"SP  - {pg0}")
    if d0:
      ris.append(f"DO  - {d0}")
    ris.append("ER  - ")
    si = sorted(iss)
    it0 = RefItem(au, yn or 0, t0, v0, vl0, is0, pg0, d0)
    return {
      "task_id": tid, "status": "valid", "resolved_edition": ed, "entry_count": len(ps),
      "lint_pass": not si, "lint_findings": si,
      "csl_entry": {"id": key0, "type": BIB_CSL[k0], "author": [{"family": a.sur, "given": a.giv} for a in au], "title": t0, "container_title": v0, "issued_year": yn, "volume": vl0, "issue": is0, "page": pg0, "doi": d0},
      "ris_record": ris, "formatted_citation": self.fmt_cit(it0, ed, str(yn) if yn is not None else "n.d.", seq=1),
    }

  def v_ris(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ed = self.ed(p["style"], ED_CONV)
    if ed is None:
      return self.inv(tid, "bad_style")
    raw_r = p["ris_text"]
    rr = _vtext(raw_r[:-1] if (isinstance(raw_r, str) and raw_r.endswith("ER  - ")) else raw_r)
    if rr is None:
      return self.inv(tid, "bad_ris")
    pc = [x.strip() for x in rr.split("|")]
    if len(pc) < 3 or any(not x for x in pc):
      return self.inv(tid, "bad_ris")
    tg = []
    for x in pc:
      h = re.fullmatch(r"([A-Z0-9]{2})\s+-\s*(.*)", x)
      if h is None or h.group(1) not in VALID_RIS:
        return self.inv(tid, "bad_ris")
      tg.append((h.group(1), h.group(2).strip()))
    if tg[0][0] != "TY" or tg[0][1] not in RIS_BIB or tg[-1][0] != "ER" or tg[-1][1] != "":
      return self.inv(tid, "bad_ris")
    rt, aus, kv = tg[0][1], [], {}
    for k, v in tg[1:-1]:
      if k in ("TY", "ER") or not v:
        return self.inv(tid, "bad_ris")
      if k == "AU":
        aus.append(v)
      else:
        kv[k] = v
    if not aus or "TI" not in kv or "PY" not in kv:
      return self.inv(tid, "bad_ris")
    yr = _year4(kv["PY"].split("/", 1)[0])
    if yr is None:
      return self.inv(tid, "bad_year")
    pa = [_one_auth(x) for x in aus]
    if any(a is None for a in pa):
      return self.inv(tid, "bad_ris")
    at: tuple[AuthorInfo, ...] = tuple(pa)  # type: ignore[arg-type]
    vn = kv.get("PB", "") if rt == "BOOK" else (kv.get("JO") or kv.get("T2") or "")
    if not vn:
      return self.inv(tid, "bad_ris")
    vl, is_, sp, ep = kv.get("VL", ""), kv.get("IS", ""), kv.get("SP", ""), kv.get("EP", "")
    pgn, pgb = (f"{sp}-{ep}", f"{sp}--{ep}") if (sp and ep) else (sp, sp)
    dc = ""
    if "DO" in kv:
      dc = _cdoi(kv["DO"]) or ""
      if not dc:
        return self.inv(tid, "bad_ris")
    ck = _ckey_base(at, yr, kv["TI"])
    if ck is None:
      return self.inv(tid, "bad_ris")
    vf = "publisher" if rt == "BOOK" else ("booktitle" if rt == "CONF" else "journal")
    ab = " and ".join(f"{a.sur}, {a.giv}" if a.giv else a.sur for a in at)
    fo = [f"author = {{{ab}}}", f"title = {{{kv['TI']}}}", f"{vf} = {{{vn}}}", f"year = {{{yr}}}"]
    for k, v in (("volume", vl), ("number", is_), ("pages", pgb), ("doi", dc)):
      if v:
        fo.append(f"{k} = {{{v}}}")
    ro = RefItem(at, yr, kv["TI"], vn, vl, is_, pgn, dc)
    return {"task_id": tid, "status": "valid", "resolved_edition": ed, "ris_type": rt, "citekey": ck, "bibtex": f"@{RIS_BIB[rt]}{{{ck}, " + ", ".join(fo) + "}", "formatted_citation": self.fmt_cit(ro, ed, str(yr), seq=1)}

  def v_id(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    kr = _vtext(p["id_type"], 40)
    if kr is None or kr.lower() not in ID_KINDS:
      return self.inv(tid, "bad_id_type")
    idn = _vtext(p["identifier"], 200)
    if idn is None:
      return self.inv(tid, "bad_identifier")
    kd = kr.lower()
    if kd == "auto":
      lo = idn.lower()
      if lo.startswith(("10.", "doi:", "https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/")):
        kd = "doi"
      elif lo.startswith(("https://orcid.org/", "http://orcid.org/", "orcid:")):
        kd = "orcid"
      elif lo.startswith(("arxiv:", "https://arxiv.org/abs/", "http://arxiv.org/abs/")) or re.fullmatch(r"[0-9]{4}\.[0-9]{4,5}(?:v[1-9][0-9]*)?", idn, flags=re.I):
        kd = "arxiv"
      elif lo.startswith("issn"):
        kd = "issn"
      else:
        cp = _compact(idn, ("isbn-13:", "isbn-10:", "isbn13:", "isbn10:", "isbn:", "isbn-13", "isbn-10", "isbn"))
        if len(cp) == 16 and _num_str(cp[:15]) and (cp[15] == "X" or "0" <= cp[15] <= "9") and cp.startswith("000"):
          kd = "orcid"
        elif len(cp) == 13 and _num_str(cp) and cp[:3] in ("978", "979"):
          kd = "isbn-13"
        elif len(cp) == 10 and _num_str(cp[:9]) and (cp[9] == "X" or "0" <= cp[9] <= "9"):
          kd = "isbn-10"
        elif len(cp) == 8 and _num_str(cp[:7]) and (cp[7] == "X" or "0" <= cp[7] <= "9"):
          kd = "issn"
        else:
          return self.inv(tid, "unrecognized_id")
    if kd == "doi":
      d = _cdoi(idn)
      return {"task_id": tid, "status": "valid", "id_type": "doi", "valid": d is not None, "check_digit_ok": None, "normalized": f"https://doi.org/{d}" if d else None, "converted": None}
    if kd == "arxiv":
      ax = _carxiv(idn)
      return {"task_id": tid, "status": "valid", "id_type": "arxiv", "valid": ax is not None, "check_digit_ok": None, "normalized": f"arXiv:{ax[0]}" if ax else None, "converted": None}
    if kd == "isbn-10":
      c = _compact(idn, ("isbn-10:", "isbn10:", "isbn:", "isbn-10", "isbn"))
      ok = _v10(c)
      return {"task_id": tid, "status": "valid", "id_type": "isbn-10", "valid": ok, "check_digit_ok": ok, "normalized": c if ok else None, "converted": _c10_13(c) if ok else None}
    if kd == "isbn-13":
      c = _compact(idn, ("isbn-13:", "isbn13:", "isbn:", "isbn-13", "isbn"))
      ok = _v13(c)
      return {"task_id": tid, "status": "valid", "id_type": "isbn-13", "valid": ok, "check_digit_ok": ok, "normalized": c if ok else None, "converted": _c13_10(c) if ok else None}
    if kd == "issn":
      c = _compact(idn, ("issn:", "issn"))
      ok = _vissn(c)
      return {"task_id": tid, "status": "valid", "id_type": "issn", "valid": ok, "check_digit_ok": ok, "normalized": f"{c[:4]}-{c[4:]}" if ok else None, "converted": None}
    c = _compact(idn, ("https://orcid.org/", "http://orcid.org/", "orcid:"))
    ok = _vorcid(c)
    return {"task_id": tid, "status": "valid", "id_type": "orcid", "valid": ok, "check_digit_ok": ok, "normalized": f"https://orcid.org/{c[0:4]}-{c[4:8]}-{c[8:12]}-{c[12:16]}" if ok else None, "converted": None}

  def v_ckey(self, tid: str, p: dict[str, Any]) -> dict[str, Any]:
    et = _vtext(p["entries"])
    if et is None:
      return self.inv(tid, "bad_entry")
    tk: set[str] = set()
    ek = p.get("existing_keys")
    if ek is not None:
      if type(ek) is not str or len(ek) > 8192 or any(ord(c) < 32 or ord(c) == 127 for c in ek):
        return self.inv(tid, "bad_existing_keys")
      if ek:
        if ek != ek.strip():
          return self.inv(tid, "bad_existing_keys")
        for s in ek.split(";"):
          t = s.strip()
          if not t or any(c.isspace() for c in t):
            return self.inv(tid, "bad_existing_keys")
          tk.add(t.lower())
    sg = [s.strip() for s in et.split(";")]
    if not sg or len(sg) > 50 or any(not s for s in sg):
      return self.inv(tid, "bad_entry")
    gn, cl = [], 0
    for s in sg:
      cs = [c.strip() for c in s.split("|")]
      if len(cs) != 3:
        return self.inv(tid, "bad_entry")
      au = _split_auths(cs[0], "&")
      if au is None or not cs[2]:
        return self.inv(tid, "bad_entry")
      yr = _year4(cs[1])
      if yr is None:
        return self.inv(tid, "bad_year")
      bs = _ckey_base(au, yr, cs[2])
      if bs is None:
        return self.inv(tid, "bad_entry")
      if bs not in tk:
        tk.add(bs)
        gn.append(bs)
        continue
      cl += 1
      asg = None
      for lt in LETTERS:
        if bs + lt not in tk:
          asg = bs + lt
          break
      if asg is None:
        return self.inv(tid, "too_many_collisions")
      tk.add(asg)
      gn.append(asg)
    return {"task_id": tid, "status": "valid", "entry_count": len(gn), "collision_count": cl, "keys": gn}

  def evaluate(self, tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
      return self.need(tid, list(MANDATORY[tid]))
    if type(payload) is not dict or any(k not in PERMITTED[tid] for k in payload):
      return self.inv(tid, "bad_shape")
    ab = [k for k in MANDATORY[tid] if k not in payload or payload[k] is None]
    if ab:
      return self.need(tid, ab)
    return {
      "acad-bib-add-reference": self.v_add,
      "acad-bib-format-list": self.v_fmt,
      "acad-bib-intext-audit": self.v_audit,
      "acad-bib-dedupe-merge": self.v_dedupe,
      "acad-bib-bibtex-lint-convert": self.v_bib,
      "acad-bib-ris-convert": self.v_ris,
      "acad-bib-doi-isbn-validate": self.v_id,
      "acad-bib-citekey-generate": self.v_ckey,
    }[tid](tid, payload)


AUDITOR = BibliographyAuditor()


def _parse_scalar(rv: str) -> Any:
  st = rv.strip()
  if st == "null":
    return None
  if st == "true":
    return True
  if st == "false":
    return False
  if st.startswith(('"', "[", "{")):
    try:
      return _decode(st)
    except Exception:
      return rv
  if len(st) <= 30 and st.isascii():
    if _num_str(st) or (st.startswith("-") and len(st) > 1 and _num_str(st[1:])):
      if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
        return int(st)
    if re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
      return float(st)
  return rv


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
  if type(raw_text) is not str or not raw_text.strip():
    return None, None
  lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
  if not lines:
    return None, None
  hd = lines[0].strip()
  mt = next((hd[len(p):].strip() for p in MEMO_PFX if hd.startswith(p)), None)
  if not mt or mt not in TITLE_TO_TASK:
    return None, None
  tid = TITLE_TO_TASK[mt]
  ne = [ln for ln in lines[1:] if ln.strip()]
  bd = ne[1:] if (ne and not ne[0].startswith(("- ", "(", "Raw payload note: "))) else ne
  if len(bd) == 1 and bd[0].strip() == "(no details provided)":
    return tid, None
  if len(bd) == 1 and bd[0].strip() == "(empty submission)":
    return tid, {}
  if len(bd) == 1 and bd[0].startswith("Raw payload note: "):
    tl = bd[0][len("Raw payload note: "):]
    try:
      return tid, _decode(tl)
    except Exception:
      return tid, tl
  fs: dict[str, Any] = {}
  for ln in bd:
    if ln.startswith("- ") and ": " in ln:
      kp, vp = ln[2:].split(": ", 1)
      fs[kp] = _parse_scalar(vp)
  return tid, fs


_parse_memo = _parse_messy_memo


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
  tid, pl = _parse_messy_memo(raw_input)
  if tid is None or tid not in MANDATORY:
    return None, None
  return tid, AUDITOR.evaluate(tid, pl)


def check_runtime(raw_input: str, output_text: str) -> list[str]:
  if type(output_text) is not str or not output_text.strip():
    return ["FIX: malformed syntax."]
  try:
    pr = _decode(output_text.strip())
  except Exception:
    return ["FIX: malformed syntax."]
  if type(pr) is not dict:
    return ["FIX: malformed syntax."]
  tid = pr.get("task_id")
  if type(tid) is not str or tid not in MANDATORY:
    if "workflow" in pr and "fields" in pr:
      wb = pr.get("workflow")
      if type(wb) is not str or wb not in MANDATORY:
        return ["FIX: unknown workflow slug. Copy the exact workflow slug from the Subject-to-workflow table."]
      return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
    return ["FIX: bad tag."]
  etid, eobj = compute_expected(raw_input)
  if etid is None or eobj is None:
    return ["FIX: bad req."]
  if tid != etid:
    return ["FIX: wrong workflow slug; match the opening Subject/Ticket/Memo/Work Request title line to the exact workflow slug in the table."]
  if not _same(pr, eobj):
    _, rf = _parse_messy_memo(raw_input)
    if rf is None:
      return ["FIX: memo has (no details provided). Emit fields as null."]
    if isinstance(rf, dict) and not rf:
      return ["FIX: memo has (empty submission). Emit fields as empty object."]
    cn = f" Memo has EXACTLY {len(rf)} bullet(s)." if isinstance(rf, dict) else ""
    if pr.get("status") == "invalid" and pr.get("error") == "bad_shape":
      return [f"FIX: unexpected or renamed bullet key, or wrong JSON type.{cn} Copy only the exact bullet keys from the memo."]
    if pr.get("status") == "needs_more_data" and (eobj.get("status") != "needs_more_data" or len(pr.get("missing", [])) > len(eobj.get("missing", []))):
      return [f"FIX: omitted memo bullet(s).{cn} Include every bullet verbatim starting from the very first bullet line."]
    if pr.get("status") == "invalid" and eobj.get("status") == "valid":
      return [f"FIX: validation error ({pr.get('error')}) from altered bullet value or JSON type.{cn} Copy every bullet value verbatim as one exact string, number, boolean, or null."]
    if pr.get("status") == "valid" and eobj.get("status") == "invalid":
      return [f"FIX: bullet value or JSON type was auto-corrected.{cn} Copy every bullet value verbatim without fixing errors or changing string/number/boolean types."]
    return [f"FIX: extracted payload disagrees with the memo bullets.{cn} Copy every bullet key and value character-for-character with exact JSON types."]
  return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
  re_ = check_runtime(case_obj["input"], output_text)
  if re_:
    return re_
  pr = _decode(output_text.strip())
  ex = case_obj.get("expected")
  if type(ex) is not dict or not _same(pr, ex):
    return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
  return []


def main(argv: list[str] | None = None) -> int:
  ap = argparse.ArgumentParser()
  ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
  ap.add_argument("--mode", choices=("runtime", "grade"))
  ap.add_argument("--case", required=True)
  ap.add_argument("--output", required=True)
  opts = ap.parse_args(argv)
  md = opts.mode or opts.phase
  if not md:
    print("FIX: specify runtime or grade phase.")
    return 1
  cd = json.loads(Path(opts.case).read_text(encoding="utf-8"))
  ot = Path(opts.output).read_text(encoding="utf-8")
  errs = check_runtime(cd["input"], ot) if md == "runtime" else check_grade(cd, ot)
  if errs:
    for ln in errs:
      print(ln)
    return 1
  print("PASS")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
