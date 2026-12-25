#!/usr/bin/env python3
"""Deterministic renderer for academic-grammar-mechanics-lint (8 workflows)."""
from __future__ import annotations
import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

def _reject_dup_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
  result: dict[str, Any] = {}
  for key, val in pairs:
    if key in result:
      raise ValueError(f"duplicate key: {key}")
    result[key] = val
  return result

def _reject_nonfinite(token: str) -> Any:
  raise ValueError(f"invalid JSON constant: {token}")

def _reject_overflow_float(raw_num: str) -> float:
  val = float(raw_num)
  if not math.isfinite(val):
    raise ValueError(f"non-finite float: {raw_num}")
  return val

def _parse_json(raw: str) -> Any:
  return json.loads(raw, object_pairs_hook=_reject_dup_keys, parse_constant=_reject_nonfinite, parse_float=_reject_overflow_float)

def _is_clean_text(val: Any, cap: int = 4000) -> str | None:
  if type(val) is not str or not val or len(val) > cap or val != val.strip():
    return None
  for ch in val:
    code = ord(ch)
    if code < 32 or code > 126:
      return None
  return val

def _int_in(val: Any, lo: int, hi: int) -> int | None:
  if type(val) is not int:
    return None
  return val if lo <= val <= hi else None

def _div_he(num: int, den: int) -> int:
  sign = -1 if num < 0 else 1
  mag = -num if num < 0 else num
  quot, rem = divmod(mag, den)
  twice = rem * 2
  if twice > den or (twice == den and (quot & 1) == 1):
    quot += 1
  return sign * quot

def _err(tid: str, code: str) -> dict[str, Any]:
  return {"task_id": tid, "status": "invalid", "error": code}

def _missing(tid: str, keys: list[str]) -> dict[str, Any]:
  return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(keys))}
REQ_FIELDS: dict[str, tuple[str, ...]] = {
  "acad-gram-article-agreement": ("text",), "acad-gram-punctuation-style": ("style", "text"),
  "acad-gram-number-rules": ("style", "text"), "acad-gram-heading-case": ("heading", "mode", "style"),
  "acad-gram-acronym-audit": ("text",), "acad-gram-passive-wordiness": ("text",),
  "acad-gram-sv-agreement": ("style", "text"), "acad-gram-readability-metrics": ("text",),
}
ALLOWED_FIELDS: dict[str, set[str]] = {
  "acad-gram-article-agreement": {"text"}, "acad-gram-punctuation-style": {"style", "text"},
  "acad-gram-number-rules": {"style", "text"}, "acad-gram-heading-case": {"heading", "mode", "style"},
  "acad-gram-acronym-audit": {"text", "min_uses"}, "acad-gram-passive-wordiness": {"text"},
  "acad-gram-sv-agreement": {"style", "text"}, "acad-gram-readability-metrics": {"text", "long_threshold"},
}

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
  if payload is None:
    return _missing(tid, list(REQ_FIELDS[tid]))
  if type(payload) is not dict:
    return _err(tid, "bad_shape")
  if not set(payload.keys()).issubset(ALLOWED_FIELDS[tid]):
    return _err(tid, "bad_shape")
  miss = [k for k in REQ_FIELDS[tid] if k not in payload or payload[k] is None]
  return _missing(tid, miss) if miss else None

def _resolve_style(val: Any, mapping: dict[str, str]) -> str | None:
  s = _is_clean_text(val, 40)
  if s is None:
    return None
  return mapping.get(s.lower())
_CONSONANT_ACRONYMS = frozenset("URL USB UFO UK UN US USA UNESCO UNICEF USSR UPS UTC UUID UI UX".split())
_SPOKEN_WORD_ACRONYMS = frozenset(
  "NASA NATO RAM ROM STEM LASER RADAR SONAR SCUBA SIDS SARS MERS MODEM FAQ LAN MAN WAN MAC SIM SIP SOC FIX HEX MAX MIN MIX NET SAT SET SIN SON SUN FIT HIT HOT LOT NOT ROT".split()
)
_SILENT_H_PREFIXES = tuple("hour honest heir honor honour herb".split())
_YOO_PREFIXES = tuple("univers unif uniqu unit unilat union unison univar use usual util utop ubiq ukulel usurp utensil uran eu ew".split())
_ONE_CONSONANT_WORDS = frozenset("one once ones oneness".split())

def _needs_an_article(word: str) -> bool:
  core = word.split("-", 1)[0]
  upper_count = sum(1 for c in core if "A" <= c <= "Z")
  if len(core) >= 2 and core.isupper() and upper_count >= 2:
    if core in _CONSONANT_ACRONYMS:
      return False
    if core[0] in "AEIOU":
      return True
    if core[0] in "FHLMNRSX" and core not in _SPOKEN_WORD_ACRONYMS:
      return True
    return False
  low = word.lower()
  base = core.lower()
  if any(base.startswith(p) for p in _SILENT_H_PREFIXES):
    return True
  if base in _ONE_CONSONANT_WORDS or low.startswith("one-"):
    return False
  if any(base.startswith(p) for p in _YOO_PREFIXES):
    return False
  return base[0] in "aeiou"

def _match_case_word(src: str, target: str) -> str:
  if src.isupper() and len(src) > 1:
    return target.upper()
  if src and src[0].isupper():
    return target[0].upper() + target[1:]
  return target
_RE_REPEAT_WORD = re.compile(r"\b([A-Za-z]+)\s+\1\b", re.IGNORECASE)
_RE_LATIN_ABBR = re.compile(r"\b([Ee]\.?[Gg]|[Ii]\.?[Ee])(\.?)(,?)(?=\s|$)")
_RE_ARTICLE = re.compile(r"\b([Aa]n?)\s+([A-Za-z][A-Za-z0-9-]*)\b")
_CONFUSABLE_SPECS: tuple[tuple[re.Pattern[str], Any], ...] = (
  (
    re.compile(
      r"\b(the|an|this|that|no|causal|direct|indirect|significant|adverse|measured|observed|net|side)\s+(affect)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{m.group(1)} {_match_case_word(m.group(2), 'effect')}",
  ),
  (
    re.compile(
      r"\b(will|would|can|could|may|might|should|must|does|did|to)\s+(effect)\s+(the|a|an|our|their|its|these|those|this|that|student|patient|sample|model|outcome|result|rate|score|growth|performance|behavior|accuracy)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{m.group(1)} {_match_case_word(m.group(2), 'affect')} {m.group(3)}",
  ),
  (
    re.compile(
      r"\b(it's)\s+(own|impact|effect|role|scope|value|mean|variance|accuracy|size|rate|limit|limits|goal|aim|purpose|design|method|methods|structure|content|result|results|outcome|outcomes|author|authors|origin|source|basis|focus|use|cost|length|depth|width|height|mass|weight|age|name|title|form|state|status|behavior|performance|capacity|output|input|data|model|sample|findings|conclusions|implications)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{_match_case_word(m.group(1), 'its')} {m.group(2)}",
  ),
  (
    re.compile(
      r"\b(its)\s+(not|been|clear\s+that|evident\s+that|likely\s+that|important\s+to|possible\s+to|necessary\s+to)\b",
      re.IGNORECASE,
    ),
    lambda m: _match_case_word(m.group(1), "it's") + " " + m.group(2),
  ),
  (
    re.compile(
      r"\b(there|they're)\s+(study|paper|data|results|findings|method|methods|model|analysis|work|approach|hypothesis|conclusions|participants|patients|students|samples|scores|report|research|experiment|experiments|survey|observations|claims|arguments)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{_match_case_word(m.group(1), 'their')} {m.group(2)}",
  ),
  (
    re.compile(r"\b(their)\s+(is|are|was|were|exists|exist|remains|remain)\b", re.IGNORECASE),
    lambda m: f"{_match_case_word(m.group(1), 'there')} {m.group(2)}",
  ),
  (
    re.compile(
      r"\b(principle)\s+(investigator|investigators|component|components|author|authors|cause|causes|factor|factors|reason|reasons|finding|findings|goal|aim|objective|axis|axes|value|values)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{_match_case_word(m.group(1), 'principal')} {m.group(2)}",
  ),
  (
    re.compile(
      r"\b(in|by|on|first|basic|core|fundamental|guiding|underlying|general|ethical|moral|scientific)\s+(principal)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{m.group(1)} {_match_case_word(m.group(2), 'principle')}",
  ),
  (
    re.compile(
      r"\b(compliment)(s|ed|ing)?\s+(each\s+other|the\s+(?:data|study|findings|results|analysis|model|method|approach|dataset|framework|evidence|theory)|existing|prior|previous|our|these|those)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{_match_case_word(m.group(1), 'complement')}{m.group(2) or ''} {m.group(3)}",
  ),
  (
    re.compile(
      r"\b(study|field|research|sampling|test|testing|trial|clinical|excavation|web|construction|breeding|nesting|binding|active|target|injection)\s+(cite|sight)(s?)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{m.group(1)} {_match_case_word(m.group(2), 'site')}{m.group(3)}",
  ),
  (
    re.compile(
      r"\b(to|we|they|authors|scholars|researchers|must|should|also|frequently|often)\s+(site|sight)\s+(the|a|an|this|that|these|those|prior|previous|recent|several|three|two|many|primary|original|key|relevant)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{m.group(1)} {_match_case_word(m.group(2), 'cite')} {m.group(3)}",
  ),
  (
    re.compile(
      r"\b(less)\s+(participants|patients|students|subjects|samples|cases|errors|mistakes|citations|papers|studies|articles|trials|observations|variables|items|words|sentences|paragraphs|rows|columns|records|respondents|schools|hospitals|days|weeks|months|years|hours|people|authors|experiments|models|features|tokens|parameters)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{_match_case_word(m.group(1), 'fewer')} {m.group(2)}",
  ),
  (
    re.compile(
      r"\b(fewer)\s+(time|water|energy|money|effort|funding|noise|error|bias|variance|evidence|information|research|attention|progress|support|stress|risk|damage|heat|light|mass|volume|space|data)\b",
      re.IGNORECASE,
    ),
    lambda m: f"{_match_case_word(m.group(1), 'less')} {m.group(2)}",
  ),
)

def _run_article_agreement(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  text = _is_clean_text(d["text"], 4000)
  if text is None:
    return _err(tid, "bad_text")
  raw_hits = []
  for m in _RE_REPEAT_WORD.finditer(text):
    raw_hits.append((m.start(), 0, m.end(), "repeated_word", m.group(0), m.group(1)))
  for m in _RE_LATIN_ABBR.finditer(text):
    raw = m.group(0)
    letters = m.group(1).replace(".", "")
    expected = f"{letters[0]}.{letters[1].lower()}.,"
    if raw != expected:
      raw_hits.append((m.start(), 1, m.end(), "latin_abbrev", raw, expected))
  for pat, repl_fn in _CONFUSABLE_SPECS:
    for m in pat.finditer(text):
      raw_hits.append((m.start(), 2, m.end(), "confusable", m.group(0), repl_fn(m)))
  for m in _RE_ARTICLE.finditer(text):
    art, nxt = m.group(1), m.group(2)
    want = "an" if _needs_an_article(nxt) else "a"
    if art.lower() != want:
      fixed_art = want.capitalize() if art[0].isupper() else want
      raw_hits.append((m.start(), 3, m.end(), "wrong_article", m.group(0), f"{fixed_art} {nxt}"))
  raw_hits.sort(key=lambda item: (item[0], item[1], -item[2]))
  kept = []
  cursor = 0
  for start, _prio, end, rule, span, sugg in raw_hits:
    if start < cursor:
      continue
    kept.append((start, end, rule, span, sugg))
    cursor = end
  pieces = []
  pos = 0
  findings = []
  for start, end, rule, span, sugg in kept:
    pieces.append(text[pos:start])
    pieces.append(sugg)
    pos = end
    findings.append({"rule": rule, "span": span, "suggestion": sugg})
  pieces.append(text[pos:])
  return {"task_id": tid, "status": "valid", "findings": findings, "finding_count": len(findings), "corrected_text": "".join(pieces), "clean": len(findings) == 0}
_PUNCT_STYLES = {"apa": "apa-7", "apa-7": "apa-7", "mla": "mla-9", "mla-9": "mla-9", "chicago": "chicago-18", "chicago-18": "chicago-18", "general-us": "general-us", "general-uk": "general-uk"}
_INTRO_NON_SERIES = frozenset(
  "however therefore moreover furthermore consequently meanwhile first second third finally overall specifically notably additionally similarly conversely alternatively instead otherwise still yet thus hence then now here there indeed yes no well while although though because since when where if unless after before until".split()
)
_CLAUSE_STARTERS = frozenset("it he she they we there which who".split())
_RE_OXFORD = re.compile(r"\b([A-Za-z][A-Za-z0-9'-]*),\s+([A-Za-z][A-Za-z0-9'-]*)\s+(and|or)\s+([A-Za-z][A-Za-z0-9'-]*)\b")
_RE_QUOTE_US = re.compile(r'"([^"\n]{1,120})"([.,])')
_RE_QUOTE_UK = re.compile(r'"([^"\n]{1,120})([.,])"')
_RE_COMMA_SPLICE = re.compile(r",\s+(however|therefore|moreover|consequently|furthermore),", re.IGNORECASE)
_RE_DOUBLE_SPACE = re.compile(r" {2,}")
_RE_DUP_PUNCT = re.compile(r"([,;?!:])\1+|(?<!\.)\.{2}(?!\.)|\.{4,}")

def _run_punctuation_style(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  edition = _resolve_style(d["style"], _PUNCT_STYLES)
  if edition is None:
    return _err(tid, "bad_style")
  text = _is_clean_text(d["text"], 4000)
  if text is None:
    return _err(tid, "bad_text")
  hits: list[tuple[int, str, str, str]] = []
  if edition != "general-uk":
    for m in _RE_OXFORD.finditer(text):
      w1, w2, conj, w3 = m.group(1), m.group(2), m.group(3), m.group(4)
      if w1.lower() in _INTRO_NON_SERIES or w2.lower() in _CLAUSE_STARTERS:
        continue
      hits.append((m.start(), "missing_oxford_comma", m.group(0), f"{w1}, {w2}, {conj} {w3}"))
    for m in _RE_QUOTE_US.finditer(text):
      inner, p = m.group(1), m.group(2)
      if inner and inner[-1] in ".,?!":
        continue
      hits.append((m.start(), "quote_punct_us", m.group(0), f'"{inner}{p}"'))
  else:
    for m in _RE_QUOTE_UK.finditer(text):
      inner, p = m.group(1), m.group(2)
      hits.append((m.start(), "quote_punct_uk", m.group(0), f'"{inner}"{p}'))
  for m in _RE_COMMA_SPLICE.finditer(text):
    adv = m.group(1).lower()
    hits.append((m.start(), "comma_splice", m.group(0), f"; {adv},"))
  if text.count('"') % 2 == 1:
    hits.append((text.rfind('"'), "unbalanced_delim", '"', 'close "'))
  for open_ch, close_ch, hint in (("(", ")", "fix ()"), ("[", "]", "fix []")):
    stack: list[int] = []
    bad_pos: int | None = None
    bad_ch = open_ch
    for idx, ch in enumerate(text):
      if ch == open_ch:
        stack.append(idx)
      elif ch == close_ch:
        if not stack:
          bad_pos = idx
          bad_ch = close_ch
          break
        stack.pop()
    if bad_pos is not None:
      hits.append((bad_pos, "unbalanced_delim", bad_ch, hint))
    elif stack:
      hits.append((stack[-1], "unbalanced_delim", open_ch, hint))
  for m in _RE_DOUBLE_SPACE.finditer(text):
    hits.append((m.start(), "double_space", m.group(0), " "))
  for m in _RE_DUP_PUNCT.finditer(text):
    span = m.group(0)
    hits.append((m.start(), "dup_punct", span, span[0]))
  hits.sort(key=lambda h: (h[0], h[1], h[2]))
  findings = [{"rule": r, "span": sp, "suggestion": sg} for _, r, sp, sg in hits]
  return {"task_id": tid, "status": "valid", "resolved_edition": edition, "findings": findings, "finding_count": len(findings), "clean": len(findings) == 0}
_NUM_STYLES = {"apa": "apa-7", "apa-7": "apa-7", "chicago": "chicago-18", "chicago-18": "chicago-18", "mla": "mla-9", "mla-9": "mla-9", "ieee": "ieee-2023", "ieee-2023": "ieee-2023"}
_ONES_WORDS = tuple("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())
_TENS_WORDS = ("", "", *("twenty thirty forty fifty sixty seventy eighty ninety".split()))
_WORD_TO_ONES = {w: i for i, w in enumerate(_ONES_WORDS)}
_WORD_TO_TENS = {w: i * 10 for i, w in enumerate(_TENS_WORDS) if w}
_UNIT_TOKENS = frozenset(
  "% percent cm mm km mg kg ml mL ms min hr hrs Hz kHz MHz GHz mV mA kW MW dB px pt dpi rpm mph psi Pa kPa MPa mol mmol kJ cal kcal bps kbps Mbps GB MB KB TB ft yd oz lb lbs g m V W K L J C F".split()
)
_DOTTED_LABELS = frozenset(("fig", "p", "pp", "ch", "sec", "no", "vol", "eq"))
_LABEL_PREV = frozenset(
  "table figure chapter experiment study grade phase stage step group part section model trial age aged score scored level tier type version page year item question case sample cohort ward".split()
) | _DOTTED_LABELS

def _int_to_words(n: int) -> str:
  if n < 20:
    return _ONES_WORDS[n]
  if n < 100:
    t, r = divmod(n, 10)
    return _TENS_WORDS[t] if r == 0 else f"{_TENS_WORDS[t]}-{_ONES_WORDS[r]}"
  if n < 1000:
    h, r = divmod(n, 100)
    return f"{_ONES_WORDS[h]} hundred" if r == 0 else f"{_ONES_WORDS[h]} hundred {_int_to_words(r)}"
  if n < 100000:
    th, r = divmod(n, 1000)
    return f"{_int_to_words(th)} thousand" if r == 0 else f"{_int_to_words(th)} thousand {_int_to_words(r)}"
  return str(n)

def _mla_spell_out(n: int) -> bool:
  if 0 <= n <= 100:
    return True
  if n < 1000 and n % 100 == 0:
    return True
  if n <= 99000 and n % 1000 == 0:
    return True
  return False

def _style_wants_words(edition: str, n: int) -> bool:
  if edition in ("apa-7", "ieee-2023"):
    return 0 <= n <= 9
  if edition == "chicago-18":
    return 0 <= n <= 100
  return _mla_spell_out(n)

def _parse_num_phrase(phrase: str) -> int | None:
  toks = phrase.lower().split()
  total = 0
  cur = 0
  for tok in toks:
    if "-" in tok:
      parts = tok.split("-")
      if len(parts) != 2 or parts[0] not in _WORD_TO_TENS or parts[1] not in _WORD_TO_ONES or _WORD_TO_ONES[parts[1]] >= 10 or _WORD_TO_ONES[parts[1]] == 0:
        return None
      cur += _WORD_TO_TENS[parts[0]] + _WORD_TO_ONES[parts[1]]
    elif tok in _WORD_TO_ONES:
      cur += _WORD_TO_ONES[tok]
    elif tok in _WORD_TO_TENS:
      cur += _WORD_TO_TENS[tok]
    elif tok == "hundred":
      if cur == 0:
        return None
      cur *= 100
    elif tok == "thousand":
      if cur == 0:
        return None
      total += cur * 1000
      cur = 0
    else:
      return None
  return total + cur
_RE_DIGIT_TOK = re.compile(r"(?<![A-Za-z0-9._:,-])(\d{1,3}(?:,\d{3})+|\d+)(?![A-Za-z0-9_]|[.,:]\d)")
_RE_WORD_NUM = re.compile(
  r"\b("
  r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
  r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
  r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?)"
  r"(?:\s+(?:thousand|hundred)(?:\s+"
  r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
  r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
  r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?)"
  r")?(?:\s+hundred(?:\s+"
  r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
  r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
  r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?)"
  r")?)?)?)\b",
  re.IGNORECASE,
)

def _is_sentence_start(text: str, pos: int) -> bool:
  before = text[:pos].rstrip()
  return not before or before[-1] in ".!?"

def _prev_word(text: str, pos: int) -> str:
  before = text[:pos].rstrip()
  if before.endswith("."):
    stem = before[:-1]
    j = len(stem)
    while j > 0 and stem[j - 1].isalpha():
      j -= 1
    abbr = stem[j:].lower()
    if abbr not in _DOTTED_LABELS or (j > 0 and (stem[j - 1].isalnum() or stem[j - 1] == "_")):
      return ""
    return abbr
  m = re.search(r"([A-Za-z]+)$", before)
  return m.group(1).lower() if m else ""

def _next_unit(text: str, end: int) -> tuple[str | None, int]:
  rest = text[end:]
  if rest.startswith("%"):
    return "%", end + 1
  if rest.startswith(("-year-old", "-point")):
    return rest.split()[0], end
  m = re.match(r"\s+([A-Za-z%]+)(?=\b|[^A-Za-z]|$)", rest)
  if m and m.group(1) in _UNIT_TOKENS:
    return m.group(1), end + m.end()
  return None, end

def _run_number_rules(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  edition = _resolve_style(d["style"], _NUM_STYLES)
  if edition is None:
    return _err(tid, "bad_style")
  text = _is_clean_text(d["text"], 4000)
  if text is None:
    return _err(tid, "bad_text")
  hits: list[tuple[int, str, str, str]] = []
  for m in _RE_DIGIT_TOK.finditer(text):
    raw = m.group(1)
    digits_only = raw.replace(",", "")
    val = int(digits_only)
    start, end = m.start(1), m.end(1)
    if _prev_word(text, start) in _LABEL_PREV:
      continue
    if _is_sentence_start(text, start):
      if val >= 100000:
        continue
      w = _int_to_words(val)
      hits.append((start, "sentence_start_numeral", raw, w[0].upper() + w[1:]))
      continue
    if len(digits_only) == 4 and "," not in raw and 1900 <= val <= 2099:
      continue
    unit, _ = _next_unit(text, end)
    if unit is not None:
      continue
    if _style_wants_words(edition, val):
      hits.append((start, "spell_out_number", raw, _int_to_words(val)))
  for m in _RE_WORD_NUM.finditer(text):
    raw = m.group(1)
    start, end = m.start(1), m.end(1)
    if _is_sentence_start(text, start):
      continue
    val = _parse_num_phrase(raw)
    if val is None:
      continue
    if raw.lower() == "one" and _next_unit(text, end)[0] is None:
      # Avoid pronoun "one" ("each one", "this one", "the one", "one of", "one may")
      after = text[end:]
      if re.match(r"\s+(?:of|may|can|must|should|could|would|will|is|was|has|might|who|that)\b", after, re.IGNORECASE):
        continue
      if _prev_word(text, start) in {"each", "every", "this", "that", "the", "no", "any", "another", "only", "which"}:
        continue
    unit, u_end = _next_unit(text, end)
    if unit is not None and not unit.startswith("-"):
      span = text[start:u_end]
      sugg = f"{val}%" if unit == "%" else f"{val} {unit}"
      hits.append((start, "use_numeral", span, sugg))
      continue
    if unit is not None and unit.startswith("-"):
      hits.append((start, "use_numeral", raw, str(val)))
      continue
    if not _style_wants_words(edition, val):
      hits.append((start, "use_numeral", raw, str(val)))
  hits.sort(key=lambda h: (h[0], h[1], h[2]))
  findings = [{"rule": r, "span": sp, "suggestion": sg} for _, r, sp, sg in hits]
  return {
    "task_id": tid,
    "status": "valid",
    "resolved_edition": edition,
    "findings": findings,
    "finding_count": len(findings),
    "clean": len(findings) == 0,
  }
_HEADING_MINOR_SHORT = frozenset("a an and as at but by for if in nor of off on or per so the to up via yet".split())
_HEADING_MINOR_MLA = _HEADING_MINOR_SHORT | frozenset(
  "with from into over under between through after before during about against among around toward towards within without across behind beyond near onto upon since until".split()
)
_HEADING_MINOR_CHICAGO = _HEADING_MINOR_MLA | frozenset("down like past".split())

def _is_acronym_part(part: str) -> bool:
  letters = [c for c in part if ("A" <= c <= "Z") or ("a" <= c <= "z")]
  return len(letters) >= 2 and all("A" <= c <= "Z" for c in letters)

def _cap_piece(part: str) -> str:
  chars = list(part.lower())
  for i, ch in enumerate(chars):
    if "a" <= ch <= "z":
      chars[i] = ch.upper()
      break
  return "".join(chars)

def _strip_edge_punct(tok: str) -> tuple[str, str, str]:
  i = 0
  while i < len(tok) and not tok[i].isalnum():
    i += 1
  j = len(tok)
  while j > i and not tok[j - 1].isalnum():
    j -= 1
  return tok[:i], tok[i:j], tok[j:]

def _format_heading_token(
  tok: str,
  *,
  mode: str,
  edition: str,
  minor_set: frozenset[str],
  force_cap: bool,
  is_last: bool,
) -> str:
  lead, core, trail = _strip_edge_punct(tok)
  if not core:
    return tok
  parts = core.split("-")
  out_parts: list[str] = []
  for p_idx, part in enumerate(parts):
    if not part:
      out_parts.append(part)
      continue
    if _is_acronym_part(part):
      out_parts.append(part)
      continue
    low = part.lower()
    if mode == "sentence":
      if force_cap and p_idx == 0:
        out_parts.append(_cap_piece(part))
      else:
        out_parts.append(low)
    else:
      # Title case
      if p_idx == 0:
        should_cap = force_cap or (is_last and len(parts) == 1) or (low not in minor_set)
        out_parts.append(_cap_piece(part) if should_cap else low)
      else:
        last_of_compound = p_idx == len(parts) - 1
        if edition in ("apa-7", "ieee-2023"):
          should_cap = last_of_compound or (low not in minor_set)
        else:
          should_cap = (is_last and last_of_compound) or (low not in minor_set)
        out_parts.append(_cap_piece(part) if should_cap else low)
  return lead + "-".join(out_parts) + trail

def _run_heading_case(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  edition = _resolve_style(d["style"], _NUM_STYLES)
  if edition is None:
    return _err(tid, "bad_style")
  mode_raw = _is_clean_text(d["mode"], 20)
  if mode_raw is None or mode_raw.lower() not in ("title", "sentence"):
    return _err(tid, "bad_mode")
  mode = mode_raw.lower()
  heading = _is_clean_text(d["heading"], 500)
  if heading is None:
    return _err(tid, "bad_heading")
  minor_set = (
    _HEADING_MINOR_SHORT
    if edition in ("apa-7", "ieee-2023")
    else (_HEADING_MINOR_MLA if edition == "mla-9" else _HEADING_MINOR_CHICAGO)
  )
  tokens = heading.split()
  formatted_tokens: list[str] = []
  changes: list[dict[str, Any]] = []
  after_break = True
  for idx, tok in enumerate(tokens):
    is_last = idx == len(tokens) - 1
    if tok == "--":
      formatted_tokens.append(tok)
      after_break = True
      continue
    if "--" in tok:
      segs = tok.split("--")
      rebuilt = []
      for s_idx, seg in enumerate(segs):
        seg_force = after_break if s_idx == 0 else True
        seg_last = is_last and (s_idx == len(segs) - 1)
        rebuilt.append(
          _format_heading_token(
            seg, mode=mode, edition=edition, minor_set=minor_set,
            force_cap=seg_force, is_last=seg_last,
          )
        )
      new_tok = "--".join(rebuilt)
    else:
      new_tok = _format_heading_token(
        tok, mode=mode, edition=edition, minor_set=minor_set,
        force_cap=after_break, is_last=is_last,
      )
    formatted_tokens.append(new_tok)
    if new_tok != tok:
      changes.append({"index": idx, "from": tok, "to": new_tok})
    after_break = new_tok.endswith((":", "?", "!", "--"))
  formatted = " ".join(formatted_tokens)
  return {"task_id": tid, "status": "valid", "resolved_edition": edition, "mode": mode, "formatted": formatted, "matches_input": formatted == heading, "changes": changes}
_IGNORED_ACRO = frozenset(
  "II III IV VI VII VIII IX XI XII XIII XIV XV XVI XVII XVIII XIX XX AM PM BC AD US UK EU UN OK ID TV CD VS NO OR IN ON AT TO OF BY AS AN IF IS IT BE DO GO SO UP WE HE ME MY PHD MD BA BS MA MS KB MB GB TB HZ KHZ MHZ GHZ KW MW DB PA KPA MPA USD EUR GBP".split()
)
_RE_ACRO_DEF = re.compile(r"(?:\b[A-Za-z][A-Za-z'-]*\s+){1,8}\(([A-Z][A-Z0-9]{1,5})\)")
_RE_ACRO_USE = re.compile(r"\b([A-Z][A-Z0-9]{1,5})\b")

def _is_valid_acro(tok: str) -> bool:
  if tok in _IGNORED_ACRO:
    return False
  return sum(1 for c in tok if "A" <= c <= "Z") >= 2

def _run_acronym_audit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  text = _is_clean_text(d["text"], 4000)
  if text is None:
    return _err(tid, "bad_text")
  min_uses = 3
  if "min_uses" in d:
    mu = _int_in(d["min_uses"], 2, 10)
    if mu is None:
      return _err(tid, "bad_min_uses")
    min_uses = mu
  defs = {}
  for m in _RE_ACRO_DEF.finditer(text):
    acr = m.group(1)
    if _is_valid_acro(acr):
      defs.setdefault(acr, []).append(m.start(1))
  uses = {}
  for m in _RE_ACRO_USE.finditer(text):
    acr = m.group(1)
    if _is_valid_acro(acr):
      uses.setdefault(acr, []).append(m.start(1))
  all_acros = sorted(set(defs) | set(uses))
  defined_rows, undefined_list, redundant_list, underused_list = [], [], [], []
  for acr in all_acros:
    dpos = defs.get(acr, [])
    upos = uses.get(acr, [])
    if dpos:
      defined_rows.append({"acronym": acr, "definitions": len(dpos), "total_uses": len(upos)})
      if len(dpos) > 1:
        redundant_list.append(acr)
      if upos and upos[0] < dpos[0]:
        undefined_list.append(acr)
      if len(upos) < min_uses:
        underused_list.append(acr)
    else:
      undefined_list.append(acr)
  return {"task_id": tid, "status": "valid", "min_uses": min_uses, "defined": defined_rows, "undefined_acronyms": undefined_list, "redundant_definitions": redundant_list, "underused_acronyms": underused_list, "clean": not (undefined_list or redundant_list or underused_list)}
_PREDICATE_ADJ_EXCLUDE = frozenset(
  "interested excited located based tired aware related concerned satisfied pleased surprised worried confused bored amazed annoyed crowded detailed experienced qualified skilled talented united married divorced committed dedicated devoted prepared organized balanced biased focused grounded rooted situated oriented suited accustomed inclined opposed supposed need seed feed speed bleed breed creed deed greed heed reed weed indeed proceed succeed exceed hundred sacred wicked naked rugged crooked jagged wretched".split()
)
_IRREG_PARTICIPLES = frozenset(
  "arisen awoken beaten begun bent bet bitten blown borne bought bound broken brought built burnt caught chosen clung cut dealt done drawn driven drunk dug eaten fallen fed felt fought found fled flung flown forbidden forgotten forgiven frozen given gone gotten ground grown heard held hidden hit hung hurt kept known laid lain led left lent let lit lost made meant met overcome overseen paid proven put read rebuilt redone rewritten ridden risen run said seen sent set shaken shed shot shown shrunk shut sold sought spent split spoken spread spun stolen stood struck strung stuck stung sung sunk swept sworn swum swung taken taught thrown told torn understood undertaken undone upheld withdrawn withheld woken won worn woven written wrung".split()
)
_RE_PASSIVE = re.compile(
  r"\b(am|is|are|was|were|be|been|being)\s+"
  r"(?:([a-z]+ly|not|never|always|often|also|already|commonly|widely|frequently|"
  r"typically|generally|usually|carefully|directly|strictly|newly|recently|"
  r"partially|fully|previously)\s+)?"
  r"([a-z]{3,})\b",
  re.IGNORECASE,
)
_WORDINESS_MAP = {
  "it is important to note that": "", "in spite of the fact that": "although",
  "at this point in time": "now", "due to the fact that": "because",
  "for the purpose of": "for", "has the ability to": "can",
  "a large number of": "many", "in the event that": "if",
  "with regard to": "regarding", "in order to": "to",
}
_WORDINESS_KEYS = tuple(sorted(_WORDINESS_MAP, key=len, reverse=True))

def _iter_wordiness(text: str) -> list[tuple[int, int]]:
  low = text.lower()
  n = len(text)
  spans: list[tuple[int, int]] = []
  i = 0
  while i < n:
    if i > 0 and (low[i - 1].isalnum() or low[i - 1] == "_"):
      i += 1
      continue
    matched = 0
    for key in _WORDINESS_KEYS:
      end = i + len(key)
      if end <= n and low.startswith(key, i) and (end == n or not (low[end].isalnum() or low[end] == "_")):
        spans.append((i, end))
        matched = end - i
        break
    i += matched if matched else 1
  return spans

def _run_passive_wordiness(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  text = _is_clean_text(d["text"], 4000)
  if text is None:
    return _err(tid, "bad_text")
  passive_spans: list[str] = []
  for m in _RE_PASSIVE.finditer(text):
    part = m.group(3).lower()
    if part in _PREDICATE_ADJ_EXCLUDE:
      continue
    if part in _IRREG_PARTICIPLES or (len(part) >= 4 and part.endswith("ed")):
      passive_spans.append(m.group(0))
  wordiness_hits: list[dict[str, str]] = []
  out_chunks: list[str] = []
  pos = 0
  cap_next = False
  for m_start, m_end in _iter_wordiness(text):
    span = text[m_start:m_end]
    repl = _WORDINESS_MAP[span.lower()]
    wordiness_hits.append({"phrase": span, "replacement": repl})
    seg = text[pos:m_start]
    if cap_next and seg.strip():
      lead_i = len(seg) - len(seg.lstrip())
      seg = seg[:lead_i] + seg[lead_i].upper() + seg[lead_i + 1:]
      cap_next = False
    out_chunks.append(seg)
    if repl == "":
      nxt_pos = m_end
      while nxt_pos < len(text) and text[nxt_pos] == " ":
        nxt_pos += 1
      pos = nxt_pos
      cap_next = cap_next or bool(span and span[0].isupper())
    else:
      should_cap = cap_next or bool(span and span[0].isupper())
      adj_repl = repl[0].upper() + repl[1:] if should_cap else repl
      cap_next = False
      out_chunks.append(adj_repl)
      pos = m_end
  tail = text[pos:]
  if cap_next and tail.strip():
    lead_i = len(tail) - len(tail.lstrip())
    tail = tail[:lead_i] + tail[lead_i].upper() + tail[lead_i + 1:]
  out_chunks.append(tail)
  concise = re.sub(r" {2,}", " ", "".join(out_chunks)).strip()
  return {"task_id": tid, "status": "valid", "passive_spans": passive_spans, "wordiness_hits": wordiness_hits, "concise_text": concise, "clean": not (passive_spans or wordiness_hits)}
_SV_STYLES = {"apa": "apa-7", "apa-7": "apa-7", "chicago": "chicago-18", "chicago-18": "chicago-18", "mla": "mla-9", "mla-9": "mla-9", "general-us": "general-us"}
_PLUR_TO_SING = {"are": "is", "were": "was", "have": "has"}
_SING_TO_PLUR = {"is": "are", "was": "were", "has": "have", "shows": "show", "suggests": "suggest", "indicates": "indicate", "demonstrates": "demonstrate", "reveals": "reveal", "remains": "remain", "appears": "appear"}
_QUANT_SKIP_NOUNS = frozenset("number lot few couple dozen pair handful variety range series majority minority total group".split())
_RE_QUANT_OF = re.compile(
  r"\b(each|neither|either)\s+of\s+(the|these|those|our|their)\s+([A-Za-z]+)\s+(are|were|have)\b",
  re.IGNORECASE,
)
_RE_QUANT_DIR = re.compile(r"\b(each|every)\s+([A-Za-z]+)\s+(are|were|have)\b", re.IGNORECASE)
_RE_EXIST_PLUR = re.compile(
  r"\b(there)\s+(is|was)\s+(many|several|numerous|few|multiple|two|three|four|five|six|seven|eight|nine|ten|[2-9]|[1-9][0-9]+)\s+([A-Za-z]+)\b",
  re.IGNORECASE,
)
_RE_EXIST_SING = re.compile(r"\b(there)\s+(are|were)\s+(a|an|one)\s+([A-Za-z]+)\b", re.IGNORECASE)
_RE_A_NUM_OF = re.compile(r"\b(a\s+number\s+of\s+[A-Za-z]+)\s+(is|was|has)\b", re.IGNORECASE)
_RE_THE_NUM_OF = re.compile(r"\b(the\s+number\s+of\s+[A-Za-z]+)\s+(are|were|have)\b", re.IGNORECASE)
_RE_DATA_SING = re.compile(
  r"\b(data)\s+(is|was|has|shows|suggests|indicates|demonstrates|reveals)\b",
  re.IGNORECASE,
)
_RE_LATIN_PLUR = re.compile(
  r"\b(criteria|phenomena|analyses|hypotheses|theses|diagnoses|indices|appendices|alumni|fungi|bacteria|media)\s+"
  r"(is|was|has|shows|suggests|indicates|remains|appears)\b",
  re.IGNORECASE,
)

def _run_sv_agreement(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  edition = _resolve_style(d["style"], _SV_STYLES)
  if edition is None:
    return _err(tid, "bad_style")
  text = _is_clean_text(d["text"], 4000)
  if text is None:
    return _err(tid, "bad_text")
  hits: list[tuple[int, str, str, str]] = []
  for m in _RE_QUANT_OF.finditer(text):
    v = _PLUR_TO_SING[m.group(4).lower()]
    hits.append((m.start(), "sv_quantifier", m.group(0), f"{m.group(1)} of {m.group(2)} {m.group(3)} {v}"))
  for m in _RE_QUANT_DIR.finditer(text):
    if m.group(2).lower() == "of":
      continue
    v = _PLUR_TO_SING[m.group(3).lower()]
    hits.append((m.start(), "sv_quantifier", m.group(0), f"{m.group(1)} {m.group(2)} {v}"))
  for m in _RE_EXIST_PLUR.finditer(text):
    v = _SING_TO_PLUR[m.group(2).lower()]
    hits.append((m.start(), "sv_existential", m.group(0), f"{m.group(1)} {v} {m.group(3)} {m.group(4)}"))
  for m in _RE_EXIST_SING.finditer(text):
    if m.group(4).lower() in _QUANT_SKIP_NOUNS:
      continue
    v = _PLUR_TO_SING[m.group(2).lower()]
    hits.append((m.start(), "sv_existential", m.group(0), f"{m.group(1)} {v} {m.group(3)} {m.group(4)}"))
  for m in _RE_A_NUM_OF.finditer(text):
    v = _SING_TO_PLUR[m.group(2).lower()]
    hits.append((m.start(), "sv_number_of", m.group(0), f"{m.group(1)} {v}"))
  for m in _RE_THE_NUM_OF.finditer(text):
    v = _PLUR_TO_SING[m.group(2).lower()]
    hits.append((m.start(), "sv_number_of", m.group(0), f"{m.group(1)} {v}"))
  if edition in ("apa-7", "chicago-18"):
    for m in _RE_DATA_SING.finditer(text):
      v = _SING_TO_PLUR[m.group(2).lower()]
      hits.append((m.start(), "sv_data_plural", m.group(0), f"{m.group(1)} {v}"))
  for m in _RE_LATIN_PLUR.finditer(text):
    v = _SING_TO_PLUR[m.group(2).lower()]
    hits.append((m.start(), "sv_latin_plural", m.group(0), f"{m.group(1)} {v}"))
  hits.sort(key=lambda h: (h[0], h[1], h[2]))
  findings = [{"rule": r, "span": sp, "suggestion": sg} for _, r, sp, sg in hits]
  return {
    "task_id": tid,
    "status": "valid",
    "resolved_edition": edition,
    "findings": findings,
    "finding_count": len(findings),
    "clean": len(findings) == 0,
  }
_RE_SENT_SPLIT = re.compile(r"[.!?]+(?=\s|$)")
_RE_WORD_TOK = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|[0-9]+(?:\.[0-9]+)?")
_RE_VOWEL_GRP = re.compile(r"[aeiouy]+")

def _count_syllables(token: str) -> int:
  letters = "".join(c for c in token.lower() if "a" <= c <= "z")
  if not letters or len(letters) <= 3:
    return 1
  stem = letters
  if stem.endswith("e") and not (stem.endswith("le") and stem[-3] not in "aeiouy"):
    stem = stem[:-1]
  groups = len(_RE_VOWEL_GRP.findall(stem))
  return groups if groups >= 1 else 1

def _run_readability_metrics(tid: str, d: dict[str, Any]) -> dict[str, Any]:
  text = _is_clean_text(d["text"], 4000)
  if text is None:
    return _err(tid, "bad_text")
  threshold = 35
  if "long_threshold" in d:
    lt = _int_in(d["long_threshold"], 10, 80)
    if lt is None:
      return _err(tid, "bad_threshold")
    threshold = lt
  raw_paras = [seg.strip() for seg in text.split("||") if seg.strip()]
  para_count = 0
  sent_word_counts: list[int] = []
  all_words: list[str] = []
  for para in raw_paras:
    p_sents = []
    for chunk in _RE_SENT_SPLIT.split(para):
      toks = _RE_WORD_TOK.findall(chunk)
      if toks:
        p_sents.append(toks)
    if p_sents:
      para_count += 1
      for toks in p_sents:
        sent_word_counts.append(len(toks))
        all_words.extend(toks)
  word_count = len(all_words)
  sent_count = len(sent_word_counts)
  if word_count == 0 or sent_count == 0:
    return _err(tid, "no_words")
  total_syl = sum(_count_syllables(w) for w in all_words)
  unique_count = len({w.lower() for w in all_words})
  avg_wps_x10 = _div_he(10 * word_count, sent_count)
  avg_spw_x100 = _div_he(100 * total_syl, word_count)
  fk_num = 39 * word_count * word_count + 1180 * total_syl * sent_count - 1559 * word_count * sent_count
  fk_den = 10 * word_count * sent_count
  fk_grade_x10 = _div_he(fk_num, fk_den)
  lex_div_bps = _div_he(10000 * unique_count, word_count)
  long_sents = [idx + 1 for idx, cnt in enumerate(sent_word_counts) if cnt > threshold]
  return {"task_id": tid, "status": "valid", "word_count": word_count, "sentence_count": sent_count, "paragraph_count": para_count, "avg_words_per_sentence_x10": avg_wps_x10, "avg_syllables_per_word_x100": avg_spw_x100, "fk_grade_x10": fk_grade_x10, "long_sentences": long_sents, "lexical_diversity_bps": lex_div_bps}
HANDLERS = {
  "acad-gram-article-agreement": _run_article_agreement, "acad-gram-punctuation-style": _run_punctuation_style,
  "acad-gram-number-rules": _run_number_rules, "acad-gram-heading-case": _run_heading_case,
  "acad-gram-acronym-audit": _run_acronym_audit, "acad-gram-passive-wordiness": _run_passive_wordiness,
  "acad-gram-sv-agreement": _run_sv_agreement, "acad-gram-readability-metrics": _run_readability_metrics,
}

def render(text: str) -> str:
  obj = _parse_json(text.strip())
  if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
    raise ValueError("renderer input must contain only workflow and fields")
  wf = obj["workflow"]
  if type(wf) is not str or wf not in HANDLERS:
    raise ValueError("unknown or missing workflow")
  payload = obj["fields"]
  pre = _check_envelope(wf, payload)
  out = pre if pre is not None else HANDLERS[wf](wf, payload)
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
    sys.stderr.write(f"FIX: {exc}\n")
    return 1
if __name__ == "__main__":
  raise SystemExit(main())
