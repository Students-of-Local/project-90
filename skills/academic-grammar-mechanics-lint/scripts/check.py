#!/usr/bin/env python3
"""Clean-room independent verifier for academic-grammar-mechanics-lint."""
from __future__ import annotations
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

def _strict_pairs(entries: list[tuple[str, Any]]) -> dict[str, Any]:
  mapping: dict[str, Any] = {}
  for name, value in entries:
    if name in mapping:
      raise ValueError("duplicate object key")
    mapping[name] = value
  return mapping

def _forbid_special(literal: str) -> Any:
  raise ValueError("non-standard JSON literal")

def _checked_float(token: str) -> float:
  fv = float(token)
  if not math.isfinite(fv):
    raise ValueError("non-finite float literal")
  return fv

def _decode_strict(source: str) -> Any:
  return json.loads(source, object_pairs_hook=_strict_pairs, parse_constant=_forbid_special, parse_float=_checked_float)

def _deep_same(left: Any, right: Any) -> bool:
  if type(left) is not type(right):
    return False
  if isinstance(left, dict):
    if len(left) != len(right):
      return False
    for k, lv in left.items():
      if k not in right or not _deep_same(lv, right[k]):
        return False
    return True
  if isinstance(left, list):
    if len(left) != len(right):
      return False
    return all(_deep_same(a, b) for a, b in zip(left, right))
  return left == right

def _half_even(numerator: int, denominator: int) -> int:
  return int(round(Fraction(numerator, denominator)))

def _ascii_str(candidate: Any, limit: int = 4000) -> str | None:
  if type(candidate) is not str:
    return None
  length = len(candidate)
  if length == 0 or length > limit:
    return None
  if candidate[0].isspace() or candidate[-1].isspace():
    return None
  if not all(32 <= ord(ch) <= 126 for ch in candidate):
    return None
  return candidate

def _bounded_int(candidate: Any, minimum: int, maximum: int) -> int | None:
  if type(candidate) is int and minimum <= candidate <= maximum:
    return candidate
  return None

def _fail_obj(workflow_id: str, reason: str) -> dict[str, Any]:
  return {"error": reason, "status": "invalid", "task_id": workflow_id}

def _need_obj(workflow_id: str, absent: list[str]) -> dict[str, Any]:
  return {"missing": sorted(set(absent)), "status": "needs_more_data", "task_id": workflow_id}
TITLE_TO_TASK: dict[str, str] = {
  "Manuscript grammar audit for repeated words, phonetic articles, and academic confusables": "acad-gram-article-agreement",
  "Style-manual punctuation check for Oxford comma, US/UK quotes, comma splices, and delimiters": "acad-gram-punctuation-style",
  "Academic number-spelling audit across APA 7, Chicago 18, MLA 9, and IEEE 2023 rules": "acad-gram-number-rules",
  "Heading title-case and sentence-case formatter pinned to academic style manuals": "acad-gram-heading-case",
  "Manuscript acronym registry for undefined, redundant, and underused abbreviations": "acad-gram-acronym-audit",
  "Academic prose audit for passive-voice spans and wordy phrase reductions": "acad-gram-passive-wordiness",
  "Subject-verb agreement audit for quantifiers, existentials, data, and Latin plurals": "acad-gram-sv-agreement",
  "Deterministic manuscript readability and lexical diversity scorecard": "acad-gram-readability-metrics",
}
_REQUIRED_BY_WORKFLOW = {
  "acad-gram-article-agreement": ("text",), "acad-gram-punctuation-style": ("style", "text"),
  "acad-gram-number-rules": ("style", "text"), "acad-gram-heading-case": ("heading", "mode", "style"),
  "acad-gram-acronym-audit": ("text",), "acad-gram-passive-wordiness": ("text",),
  "acad-gram-sv-agreement": ("style", "text"), "acad-gram-readability-metrics": ("text",),
}
_OPTIONAL_BY_WORKFLOW = {"acad-gram-acronym-audit": frozenset({"min_uses"}), "acad-gram-readability-metrics": frozenset({"long_threshold"})}

class GrammarOracle:
  """Clean-room independent verification engine for all 8 grammar & mechanics workflows."""
  PUNCT_EDITIONS = {"apa": "apa-7", "apa-7": "apa-7", "mla": "mla-9", "mla-9": "mla-9", "chicago": "chicago-18", "chicago-18": "chicago-18", "general-us": "general-us", "general-uk": "general-uk"}
  MANUAL_EDITIONS = {"apa": "apa-7", "apa-7": "apa-7", "chicago": "chicago-18", "chicago-18": "chicago-18", "mla": "mla-9", "mla-9": "mla-9", "ieee": "ieee-2023", "ieee-2023": "ieee-2023"}
  SV_EDITIONS = {"apa": "apa-7", "apa-7": "apa-7", "chicago": "chicago-18", "chicago-18": "chicago-18", "mla": "mla-9", "mla-9": "mla-9", "general-us": "general-us"}
  CONS_INITIALISMS = frozenset("UFO UI UK UN UNESCO UNICEF UPS URL US USA USB USSR UTC UUID UX".split())
  WORD_ACRONYMS = frozenset(
    "FAQ FIT FIX HEX HIT HOT LAN LASER LOT MAC MAN MAX MERS MIN MIX MODEM NASA NATO NET NOT RADAR RAM ROM ROT SARS SAT SCUBA SET SIDS SIM SIN SIP SOC SON SONAR STEM SUN WAN".split()
  )
  SILENT_H_STEMS = tuple("herb heir honest honor honour hour".split())
  HARD_U_STEMS = tuple("eu ew ubiq ukulel unif unilat union uniqu unison unit univar univers uran use usual usurp utensil util utop".split())
  W_SOUND_ONE = frozenset("once one oneness ones".split())
  NON_LIST_STARTERS = frozenset(
    "additionally after alternatively although because before consequently conversely finally first furthermore hence here however if indeed instead meanwhile moreover no notably now otherwise overall second similarly since specifically still then there therefore third though thus unless until well when where while yes yet".split()
  )
  SUBJECT_PRONOUNS = frozenset("he it she there they we which who".split())
  SMALL_NUMS = tuple("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())
  DECADE_NUMS = ("", "", *("twenty thirty forty fifty sixty seventy eighty ninety".split()))
  MEASUREMENT_UNITS = frozenset(
    "% C F GB GHz Hz J K KB L MB MHz MPa MW Mbps Pa TB V W bps cal cm dB dpi ft g hr hrs kHz kJ kPa kW kbps kcal kg km lb lbs m mA mL mV mg min ml mm mmol mol mph ms oz percent psi pt px rpm yd".split()
  )
  DOTTED_LABELS = frozenset(("ch", "eq", "fig", "no", "p", "pp", "sec", "vol"))
  NUMBERED_LABELS = frozenset(
    "age aged case chapter cohort experiment figure grade group item level model page part phase question sample score scored section stage step study table tier trial type version ward year".split()
  ) | DOTTED_LABELS
  SHORT_MINORS = frozenset("a an and as at but by for if in nor of off on or per so the to up via yet".split())
  MLA_MINORS = SHORT_MINORS | frozenset(
    "about across after against among around before behind between beyond during from into near onto over since through toward towards under until upon with within without".split()
  )
  CHICAGO_MINORS = MLA_MINORS | frozenset("down like past".split())
  SKIP_ABBR = frozenset(
    "AD AM AN AS AT BA BC BE BS BY CD DB DO EU EUR GB GBP GHZ GO HE HZ ID IF II III IN IS IT IV IX KB KHZ KPA KW MA MB MD ME MHZ MPA MS MW MY NO OF OK ON OR PA PHD PM SO TB TO TV UK UN UP US USD VI VII VIII VS WE XI XII XIII XIV XIX XV XVI XVII XVIII XX".split()
  )
  ADJECTIVE_EXCL = frozenset(
    "accustomed amazed annoyed aware balanced based biased bleed bored breed committed concerned confused creed crooked crowded dedicated deed detailed devoted divorced exceed excited experienced feed focused greed grounded heed hundred inclined indeed interested jagged located married naked need opposed organized oriented pleased prepared proceed qualified reed related rooted rugged sacred satisfied seed situated skilled speed succeed suited supposed surprised talented tired united weed wicked worried wretched".split()
  )
  IRREGULAR_PP = frozenset(
    "arisen awoken beaten begun bent bet bitten blown borne bought bound broken brought built burnt caught chosen clung cut dealt done drawn driven drunk dug eaten fallen fed felt fought found fled flung flown forbidden forgotten forgiven frozen given gone gotten ground grown heard held hidden hit hung hurt kept known laid lain led left lent let lit lost made meant met overcome overseen paid proven put read rebuilt redone rewritten ridden risen run said seen sent set shaken shed shot shown shrunk shut sold sought spent split spoken spread spun stolen stood struck strung stuck stung sung sunk swept sworn swum swung taken taught thrown told torn understood undertaken undone upheld withdrawn withheld woken won worn woven written wrung".split()
  )
  CLUTTER_PHRASES = (
    ("it is important to note that", ""), ("in spite of the fact that", "although"),
    ("at this point in time", "now"), ("due to the fact that", "because"),
    ("for the purpose of", "for"), ("has the ability to", "can"),
    ("a large number of", "many"), ("in the event that", "if"),
    ("with regard to", "regarding"), ("in order to", "to"),
  )
  TO_SINGULAR = {"are": "is", "were": "was", "have": "has"}
  TO_PLURAL = {"is": "are", "was": "were", "has": "have", "shows": "show", "suggests": "suggest", "indicates": "indicate", "demonstrates": "demonstrate", "reveals": "reveal", "remains": "remain", "appears": "appear"}
  COLLECTIVE_QUANT = frozenset("couple dozen few group handful lot majority minority number pair range series total variety".split())
  @staticmethod
  def _case_transfer(original: str, replacement: str) -> str:
    if len(original) > 1 and original.isupper():
      return replacement.upper()
    if original and original[0].isupper():
      return replacement[0].upper() + replacement[1:]
    return replacement
  def _vowel_sound(self, token: str) -> bool:
    head = token.partition("-")[0]
    if len(head) >= 2 and head.isupper():
      caps = len([c for c in head if "A" <= c <= "Z"])
      if caps >= 2:
        if head in self.CONS_INITIALISMS:
          return False
        if head[0] in "AEIOU":
          return True
        return head[0] in "FHLMNRSX" and head not in self.WORD_ACRONYMS
    lower_full = token.lower()
    lower_head = head.lower()
    for stem in self.SILENT_H_STEMS:
      if lower_head.startswith(stem):
        return True
    if lower_head in self.W_SOUND_ONE or lower_full.startswith("one-"):
      return False
    for stem in self.HARD_U_STEMS:
      if lower_head.startswith(stem):
        return False
    return lower_head[0] in "aeiou"
  def verify_article_agreement(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    prose = _ascii_str(rec["text"], 4000)
    if prose is None:
      return _fail_obj(wf, "bad_text")
    candidates = []
    for match in re.finditer(r"\b([A-Za-z]+)\s+\1\b", prose, re.IGNORECASE):
      candidates.append((match.start(), 0, match.end(), "repeated_word", match.group(0), match.group(1)))
    for match in re.finditer(r"\b([Ee]\.?[Gg]|[Ii]\.?[Ee])(\.?)(,?)(?=\s|$)", prose):
      pair = match.group(1).replace(".", "")
      canonical = f"{pair[0]}.{pair[1].lower()}.,"
      if match.group(0) != canonical:
        candidates.append((match.start(), 1, match.end(), "latin_abbrev", match.group(0), canonical))
    conf_rules = (
      (
        re.compile(r"\b(the|an|this|that|no|causal|direct|indirect|significant|adverse|measured|observed|net|side)\s+(affect)\b", re.IGNORECASE),
        lambda g: f"{g[1]} {self._case_transfer(g[2], 'effect')}",
      ),
      (
        re.compile(r"\b(will|would|can|could|may|might|should|must|does|did|to)\s+(effect)\s+(the|a|an|our|their|its|these|those|this|that|student|patient|sample|model|outcome|result|rate|score|growth|performance|behavior|accuracy)\b", re.IGNORECASE),
        lambda g: f"{g[1]} {self._case_transfer(g[2], 'affect')} {g[3]}",
      ),
      (
        re.compile(r"\b(it's)\s+(own|impact|effect|role|scope|value|mean|variance|accuracy|size|rate|limit|limits|goal|aim|purpose|design|method|methods|structure|content|result|results|outcome|outcomes|author|authors|origin|source|basis|focus|use|cost|length|depth|width|height|mass|weight|age|name|title|form|state|status|behavior|performance|capacity|output|input|data|model|sample|findings|conclusions|implications)\b", re.IGNORECASE),
        lambda g: f"{self._case_transfer(g[1], 'its')} {g[2]}",
      ),
      (
        re.compile(r"\b(its)\s+(not|been|clear\s+that|evident\s+that|likely\s+that|important\s+to|possible\s+to|necessary\s+to)\b", re.IGNORECASE),
        lambda g: self._case_transfer(g[1], "it's") + " " + g[2],
      ),
      (
        re.compile(r"\b(there|they're)\s+(study|paper|data|results|findings|method|methods|model|analysis|work|approach|hypothesis|conclusions|participants|patients|students|samples|scores|report|research|experiment|experiments|survey|observations|claims|arguments)\b", re.IGNORECASE),
        lambda g: f"{self._case_transfer(g[1], 'their')} {g[2]}",
      ),
      (
        re.compile(r"\b(their)\s+(is|are|was|were|exists|exist|remains|remain)\b", re.IGNORECASE),
        lambda g: f"{self._case_transfer(g[1], 'there')} {g[2]}",
      ),
      (
        re.compile(r"\b(principle)\s+(investigator|investigators|component|components|author|authors|cause|causes|factor|factors|reason|reasons|finding|findings|goal|aim|objective|axis|axes|value|values)\b", re.IGNORECASE),
        lambda g: f"{self._case_transfer(g[1], 'principal')} {g[2]}",
      ),
      (
        re.compile(r"\b(in|by|on|first|basic|core|fundamental|guiding|underlying|general|ethical|moral|scientific)\s+(principal)\b", re.IGNORECASE),
        lambda g: f"{g[1]} {self._case_transfer(g[2], 'principle')}",
      ),
      (
        re.compile(r"\b(compliment)(s|ed|ing)?\s+(each\s+other|the\s+(?:data|study|findings|results|analysis|model|method|approach|dataset|framework|evidence|theory)|existing|prior|previous|our|these|those)\b", re.IGNORECASE),
        lambda g: f"{self._case_transfer(g[1], 'complement')}{g[2] or ''} {g[3]}",
      ),
      (
        re.compile(r"\b(study|field|research|sampling|test|testing|trial|clinical|excavation|web|construction|breeding|nesting|binding|active|target|injection)\s+(cite|sight)(s?)\b", re.IGNORECASE),
        lambda g: f"{g[1]} {self._case_transfer(g[2], 'site')}{g[3]}",
      ),
      (
        re.compile(r"\b(to|we|they|authors|scholars|researchers|must|should|also|frequently|often)\s+(site|sight)\s+(the|a|an|this|that|these|those|prior|previous|recent|several|three|two|many|primary|original|key|relevant)\b", re.IGNORECASE),
        lambda g: f"{g[1]} {self._case_transfer(g[2], 'cite')} {g[3]}",
      ),
      (
        re.compile(r"\b(less)\s+(participants|patients|students|subjects|samples|cases|errors|mistakes|citations|papers|studies|articles|trials|observations|variables|items|words|sentences|paragraphs|rows|columns|records|respondents|schools|hospitals|days|weeks|months|years|hours|people|authors|experiments|models|features|tokens|parameters)\b", re.IGNORECASE),
        lambda g: f"{self._case_transfer(g[1], 'fewer')} {g[2]}",
      ),
      (
        re.compile(r"\b(fewer)\s+(time|water|energy|money|effort|funding|noise|error|bias|variance|evidence|information|research|attention|progress|support|stress|risk|damage|heat|light|mass|volume|space|data)\b", re.IGNORECASE),
        lambda g: f"{self._case_transfer(g[1], 'less')} {g[2]}",
      ),
    )
    for pattern, builder in conf_rules:
      for match in pattern.finditer(prose):
        groups = {i: match.group(i) for i in range(match.re.groups + 1)}
        candidates.append((match.start(), 2, match.end(), "confusable", match.group(0), builder(groups)))
    for match in re.finditer(r"\b([Aa]n?)\s+([A-Za-z][A-Za-z0-9-]*)\b", prose):
      article, target = match.group(1), match.group(2)
      expected_art = "an" if self._vowel_sound(target) else "a"
      if article.lower() != expected_art:
        cased_art = expected_art.upper() if (article[0].isupper() and len(expected_art) == 1) else (
          expected_art.capitalize() if article[0].isupper() else expected_art
        )
        candidates.append((match.start(), 3, match.end(), "wrong_article", match.group(0), f"{cased_art} {target}"))
    candidates.sort(key=lambda row: (row[0], row[1], -row[2]))
    chosen = []
    watermark = 0
    for st, _rank, en, kind, orig, fix in candidates:
      if st >= watermark:
        chosen.append((st, en, kind, orig, fix))
        watermark = en
    rebuilt = []
    cursor = 0
    report = []
    for st, en, kind, orig, fix in chosen:
      rebuilt.append(prose[cursor:st])
      rebuilt.append(fix)
      cursor = en
      report.append({"rule": kind, "span": orig, "suggestion": fix})
    rebuilt.append(prose[cursor:])
    return {"clean": len(report) == 0, "corrected_text": "".join(rebuilt), "finding_count": len(report), "findings": report, "status": "valid", "task_id": wf}
  def verify_punctuation_style(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    raw_style = _ascii_str(rec["style"], 40)
    edition = self.PUNCT_EDITIONS.get(raw_style.lower()) if raw_style is not None else None
    if edition is None:
      return _fail_obj(wf, "bad_style")
    prose = _ascii_str(rec["text"], 4000)
    if prose is None:
      return _fail_obj(wf, "bad_text")
    issues: list[tuple[int, str, str, str]] = []
    is_uk = edition == "general-uk"
    if not is_uk:
      for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9'-]*),\s+([A-Za-z][A-Za-z0-9'-]*)\s+(and|or)\s+([A-Za-z][A-Za-z0-9'-]*)\b", prose):
        a, b, conj, c = m.groups()
        if a.lower() not in self.NON_LIST_STARTERS and b.lower() not in self.SUBJECT_PRONOUNS:
          issues.append((m.start(), "missing_oxford_comma", m.group(0), f"{a}, {b}, {conj} {c}"))
      for m in re.finditer(r'"([^"\n]{1,120})"([.,])', prose):
        body, mark = m.groups()
        if body and body[-1] not in ".,?!":
          issues.append((m.start(), "quote_punct_us", m.group(0), f'"{body}{mark}"'))
    else:
      for m in re.finditer(r'"([^"\n]{1,120})([.,])"', prose):
        body, mark = m.groups()
        issues.append((m.start(), "quote_punct_uk", m.group(0), f'"{body}"{mark}'))
    for m in re.finditer(r",\s+(however|therefore|moreover|consequently|furthermore),", prose, re.IGNORECASE):
      issues.append((m.start(), "comma_splice", m.group(0), f"; {m.group(1).lower()},"))
    if (prose.count('"') & 1) == 1:
      issues.append((prose.rfind('"'), "unbalanced_delim", '"', 'close "'))
    for opener, closer, label in (("(", ")", "fix ()"), ("[", "]", "fix []")):
      stack: list[int] = []
      stray: int | None = None
      for pos, ch in enumerate(prose):
        if ch == opener:
          stack.append(pos)
        elif ch == closer:
          if not stack:
            stray = pos
            break
          stack.pop()
      if stray is not None:
        issues.append((stray, "unbalanced_delim", closer, label))
      elif stack:
        issues.append((stack[-1], "unbalanced_delim", opener, label))
    for m in re.finditer(r" {2,}", prose):
      issues.append((m.start(), "double_space", m.group(0), " "))
    for m in re.finditer(r"([,;?!:])\1+|(?<!\.)\.{2}(?!\.)|\.{4,}", prose):
      issues.append((m.start(), "dup_punct", m.group(0), m.group(0)[0]))
    issues.sort(key=lambda item: (item[0], item[1], item[2]))
    findings = [{"rule": r, "span": sp, "suggestion": sg} for _, r, sp, sg in issues]
    return {"clean": len(findings) == 0, "finding_count": len(findings), "findings": findings, "resolved_edition": edition, "status": "valid", "task_id": wf}
  def _spell_number(self, value: int) -> str:
    if value < 20:
      return self.SMALL_NUMS[value]
    if value < 100:
      tens_idx, ones_idx = divmod(value, 10)
      return self.DECADE_NUMS[tens_idx] if ones_idx == 0 else f"{self.DECADE_NUMS[tens_idx]}-{self.SMALL_NUMS[ones_idx]}"
    if value < 1000:
      h_idx, rem = divmod(value, 100)
      prefix = f"{self.SMALL_NUMS[h_idx]} hundred"
      return prefix if rem == 0 else f"{prefix} {self._spell_number(rem)}"
    if value < 100000:
      th_idx, rem = divmod(value, 1000)
      prefix = f"{self._spell_number(th_idx)} thousand"
      return prefix if rem == 0 else f"{prefix} {self._spell_number(rem)}"
    return str(value)
  def _words_to_int(self, text_phrase: str) -> int | None:
    ones_map = {w: idx for idx, w in enumerate(self.SMALL_NUMS)}
    tens_map = {w: idx * 10 for idx, w in enumerate(self.DECADE_NUMS) if w}
    accum = 0
    block = 0
    for piece in text_phrase.lower().split():
      if "-" in piece:
        left, sep, right = piece.partition("-")
        if "-" in right or left not in tens_map or right not in ones_map:
          return None
        unit_val = ones_map[right]
        if not (1 <= unit_val <= 9):
          return None
        block += tens_map[left] + unit_val
      elif piece in ones_map:
        block += ones_map[piece]
      elif piece in tens_map:
        block += tens_map[piece]
      elif piece == "hundred":
        if block == 0:
          return None
        block *= 100
      elif piece == "thousand":
        if block == 0:
          return None
        accum += block * 1000
        block = 0
      else:
        return None
    return accum + block
  def _should_spell(self, edition: str, number: int) -> bool:
    if edition in ("apa-7", "ieee-2023"):
      return 0 <= number <= 9
    if edition == "chicago-18":
      return 0 <= number <= 100
    return (0 <= number <= 100) or (number < 1000 and number % 100 == 0) or (number <= 99000 and number % 1000 == 0)
  def _trailing_unit(self, text: str, idx: int) -> tuple[str | None, int]:
    suffix = text[idx:]
    if suffix.startswith("%"):
      return "%", idx + 1
    if suffix.startswith("-year-old") or suffix.startswith("-point"):
      return suffix.split()[0], idx
    m = re.match(r"\s+([A-Za-z%]+)(?=\b|[^A-Za-z]|$)", suffix)
    if m and m.group(1) in self.MEASUREMENT_UNITS:
      return m.group(1), idx + m.end()
    return None, idx
  def _preceding_token(self, text: str, idx: int) -> str:
    prefix = text[:idx].rstrip()
    if prefix.endswith("."):
      trimmed = prefix[:-1]
      pos = len(trimmed)
      while pos > 0 and trimmed[pos - 1].isalpha():
        pos -= 1
      tok = trimmed[pos:].lower()
      if tok not in self.DOTTED_LABELS:
        return ""
      if pos > 0 and (trimmed[pos - 1].isalnum() or trimmed[pos - 1] == "_"):
        return ""
      return tok
    m = re.search(r"([A-Za-z]+)$", prefix)
    return m.group(1).lower() if m else ""
  def verify_number_rules(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    raw_style = _ascii_str(rec["style"], 40)
    edition = self.MANUAL_EDITIONS.get(raw_style.lower()) if raw_style is not None else None
    if edition is None:
      return _fail_obj(wf, "bad_style")
    prose = _ascii_str(rec["text"], 4000)
    if prose is None:
      return _fail_obj(wf, "bad_text")
    issues: list[tuple[int, str, str, str]] = []
    for m in re.finditer(r"(?<![A-Za-z0-9._:,-])(\d{1,3}(?:,\d{3})+|\d+)(?![A-Za-z0-9_]|[.,:]\d)", prose):
      digits = m.group(1)
      plain = digits.replace(",", "")
      val = int(plain)
      st, en = m.start(1), m.end(1)
      if self._preceding_token(prose, st) in self.NUMBERED_LABELS:
        continue
      prefix_trim = prose[:st].rstrip()
      if not prefix_trim or prefix_trim[-1] in ".!?":
        if val >= 100000:
          continue
        spelled = self._spell_number(val)
        issues.append((st, "sentence_start_numeral", digits, spelled[0].upper() + spelled[1:]))
        continue
      if len(plain) == 4 and "," not in digits and 1900 <= val <= 2099:
        continue
      unit, _ = self._trailing_unit(prose, en)
      if unit is not None:
        continue
      if self._should_spell(edition, val):
        issues.append((st, "spell_out_number", digits, self._spell_number(val)))
    word_re = re.compile(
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
    for m in word_re.finditer(prose):
      phrase = m.group(1)
      st, en = m.start(1), m.end(1)
      prefix_trim = prose[:st].rstrip()
      if not prefix_trim or prefix_trim[-1] in ".!?":
        continue
      val = self._words_to_int(phrase)
      if val is None:
        continue
      unit, u_end = self._trailing_unit(prose, en)
      if phrase.lower() == "one" and unit is None:
        if re.match(r"\s+(?:of|may|can|must|should|could|would|will|is|was|has|might|who|that)\b", prose[en:], re.IGNORECASE):
          continue
        if self._preceding_token(prose, st) in {"any", "another", "each", "every", "no", "only", "that", "the", "this", "which"}:
          continue
      if unit is not None:
        if unit.startswith("-"):
          issues.append((st, "use_numeral", phrase, str(val)))
        else:
          sugg = f"{val}%" if unit == "%" else f"{val} {unit}"
          issues.append((st, "use_numeral", prose[st:u_end], sugg))
        continue
      if not self._should_spell(edition, val):
        issues.append((st, "use_numeral", phrase, str(val)))
    issues.sort(key=lambda item: (item[0], item[1], item[2]))
    findings = [{"rule": r, "span": sp, "suggestion": sg} for _, r, sp, sg in issues]
    return {"clean": len(findings) == 0, "finding_count": len(findings), "findings": findings, "resolved_edition": edition, "status": "valid", "task_id": wf}
  def _transform_heading_word(
    self, raw_word: str, mode: str, edition: str, minors: frozenset[str], force_upper: bool, final_word: bool,
  ) -> str:
    left_i = 0
    while left_i < len(raw_word) and not raw_word[left_i].isalnum():
      left_i += 1
    right_i = len(raw_word)
    while right_i > left_i and not raw_word[right_i - 1].isalnum():
      right_i -= 1
    prefix, body, suffix = raw_word[:left_i], raw_word[left_i:right_i], raw_word[right_i:]
    if not body:
      return raw_word
    subparts = body.split("-")
    rebuilt: list[str] = []
    for idx, sub in enumerate(subparts):
      if not sub:
        rebuilt.append(sub)
        continue
      alpha = [ch for ch in sub if ch.isalpha()]
      if len(alpha) >= 2 and all(ch.isupper() for ch in alpha):
        rebuilt.append(sub)
        continue
      low = sub.lower()
      cap_ver = re.sub(r"[a-z]", lambda mo: mo.group(0).upper(), low, count=1)
      if mode == "sentence":
        rebuilt.append(cap_ver if (force_upper and idx == 0) else low)
      else:
        is_end = idx == len(subparts) - 1
        if idx == 0:
          want_cap = force_upper or (final_word and len(subparts) == 1) or (low not in minors)
        elif edition in ("apa-7", "ieee-2023"):
          want_cap = is_end or (low not in minors)
        else:
          want_cap = (final_word and is_end) or (low not in minors)
        rebuilt.append(cap_ver if want_cap else low)
    return prefix + "-".join(rebuilt) + suffix
  def verify_heading_case(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    raw_style = _ascii_str(rec["style"], 40)
    edition = self.MANUAL_EDITIONS.get(raw_style.lower()) if raw_style is not None else None
    if edition is None:
      return _fail_obj(wf, "bad_style")
    raw_mode = _ascii_str(rec["mode"], 20)
    if raw_mode is None or raw_mode.lower() not in ("sentence", "title"):
      return _fail_obj(wf, "bad_mode")
    mode = raw_mode.lower()
    heading = _ascii_str(rec["heading"], 500)
    if heading is None:
      return _fail_obj(wf, "bad_heading")
    if edition in ("apa-7", "ieee-2023"):
      minors = self.SHORT_MINORS
    elif edition == "mla-9":
      minors = self.MLA_MINORS
    else:
      minors = self.CHICAGO_MINORS
    words = heading.split()
    out_words: list[str] = []
    diffs: list[dict[str, Any]] = []
    cap_next = True
    for pos, word in enumerate(words):
      final = pos == len(words) - 1
      if word == "--":
        out_words.append(word)
        cap_next = True
        continue
      if "--" in word:
        chunks = word.split("--")
        converted = [
          self._transform_heading_word(
            seg, mode, edition, minors,
            cap_next if ci == 0 else True,
            final and ci == len(chunks) - 1,
          )
          for ci, seg in enumerate(chunks)
        ]
        updated = "--".join(converted)
      else:
        updated = self._transform_heading_word(word, mode, edition, minors, cap_next, final)
      out_words.append(updated)
      if updated != word:
        diffs.append({"from": word, "index": pos, "to": updated})
      cap_next = updated.endswith((":", "?", "!", "--"))
    result_text = " ".join(out_words)
    return {"changes": diffs, "formatted": result_text, "matches_input": result_text == heading, "mode": mode, "resolved_edition": edition, "status": "valid", "task_id": wf}
  def verify_acronym_audit(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    prose = _ascii_str(rec["text"], 4000)
    if prose is None:
      return _fail_obj(wf, "bad_text")
    min_uses = 3
    if "min_uses" in rec:
      parsed_min = _bounded_int(rec["min_uses"], 2, 10)
      if parsed_min is None:
        return _fail_obj(wf, "bad_min_uses")
      min_uses = parsed_min
    def_map = {}
    for m in re.finditer(r"(?:\b[A-Za-z][A-Za-z'-]*\s+){1,8}\(([A-Z][A-Z0-9]{1,5})\)", prose):
      abbr = m.group(1)
      if abbr not in self.SKIP_ABBR and sum(c.isupper() for c in abbr) >= 2:
        def_map.setdefault(abbr, []).append(m.start(1))
    occ_map = {}
    for m in re.finditer(r"\b([A-Z][A-Z0-9]{1,5})\b", prose):
      abbr = m.group(1)
      if abbr not in self.SKIP_ABBR and sum(c.isupper() for c in abbr) >= 2:
        occ_map.setdefault(abbr, []).append(m.start(1))
    defined_info, undef, redundant, underused = [], [], [], []
    for abbr in sorted(set(def_map) | set(occ_map)):
      d_list = def_map.get(abbr, [])
      u_list = occ_map.get(abbr, [])
      if not d_list:
        undef.append(abbr)
        continue
      defined_info.append({"acronym": abbr, "definitions": len(d_list), "total_uses": len(u_list)})
      if len(d_list) > 1:
        redundant.append(abbr)
      if u_list and u_list[0] < d_list[0]:
        undef.append(abbr)
      if len(u_list) < min_uses:
        underused.append(abbr)
    return {"clean": len(undef) == 0 and len(redundant) == 0 and len(underused) == 0, "defined": defined_info, "min_uses": min_uses, "redundant_definitions": redundant, "status": "valid", "task_id": wf, "undefined_acronyms": undef, "underused_acronyms": underused}
  def verify_passive_wordiness(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    prose = _ascii_str(rec["text"], 4000)
    if prose is None:
      return _fail_obj(wf, "bad_text")
    passive_pat = re.compile(
      r"\b(am|is|are|was|were|be|been|being)\s+"
      r"(?:([a-z]+ly|not|never|always|often|also|already|commonly|widely|frequently|"
      r"typically|generally|usually|carefully|directly|strictly|newly|recently|"
      r"partially|fully|previously)\s+)?"
      r"([a-z]{3,})\b",
      re.IGNORECASE,
    )
    passives: list[str] = []
    for m in passive_pat.finditer(prose):
      word = m.group(3).lower()
      if word in self.ADJECTIVE_EXCL:
        continue
      if word in self.IRREGULAR_PP or (len(word) >= 4 and word.endswith("ed")):
        passives.append(m.group(0))
    phrase_map = dict(self.CLUTTER_PHRASES)
    ordered_phrases = tuple(sorted(phrase_map, key=len, reverse=True))
    low_prose = prose.lower()
    prose_len = len(prose)
    matches: list[tuple[int, int]] = []
    cursor = 0
    while cursor < prose_len:
      left_ok = cursor == 0 or not (low_prose[cursor - 1].isalnum() or low_prose[cursor - 1] == "_")
      hit_end = -1
      if left_ok:
        for cand in ordered_phrases:
          end_pos = cursor + len(cand)
          if end_pos <= prose_len and low_prose.startswith(cand, cursor):
            if end_pos == prose_len or not (low_prose[end_pos].isalnum() or low_prose[end_pos] == "_"):
              hit_end = end_pos
              break
      if hit_end != -1:
        matches.append((cursor, hit_end))
        cursor = hit_end
      else:
        cursor += 1
    hits: list[dict[str, str]] = []
    buf: list[str] = []
    offset = 0
    promote_case = False
    for st_pos, en_pos in matches:
      found = prose[st_pos:en_pos]
      target = phrase_map[found.lower()]
      hits.append({"phrase": found, "replacement": target})
      gap = prose[offset:st_pos]
      if promote_case and gap.strip():
        idx_c = len(gap) - len(gap.lstrip(" "))
        gap = gap[:idx_c] + gap[idx_c].upper() + gap[idx_c + 1:]
        promote_case = False
      buf.append(gap)
      if not target:
        nxt = en_pos
        while nxt < len(prose) and prose[nxt] == " ":
          nxt += 1
        offset = nxt
        promote_case = promote_case or bool(found and found[0].isupper())
      else:
        up_flag = promote_case or bool(found and found[0].isupper())
        sub = target[0].upper() + target[1:] if up_flag else target
        promote_case = False
        buf.append(sub)
        offset = en_pos
    rem = prose[offset:]
    if promote_case and rem.strip():
      idx_c = len(rem) - len(rem.lstrip(" "))
      rem = rem[:idx_c] + rem[idx_c].upper() + rem[idx_c + 1:]
    buf.append(rem)
    tight = " ".join("".join(buf).split())
    return {"clean": len(passives) == 0 and len(hits) == 0, "concise_text": tight, "passive_spans": passives, "status": "valid", "task_id": wf, "wordiness_hits": hits}
  def verify_sv_agreement(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    raw_style = _ascii_str(rec["style"], 40)
    edition = self.SV_EDITIONS.get(raw_style.lower()) if raw_style is not None else None
    if edition is None:
      return _fail_obj(wf, "bad_style")
    prose = _ascii_str(rec["text"], 4000)
    if prose is None:
      return _fail_obj(wf, "bad_text")
    issues: list[tuple[int, str, str, str]] = []
    for m in re.finditer(r"\b(each|neither|either)\s+of\s+(the|these|those|our|their)\s+([A-Za-z]+)\s+(are|were|have)\b", prose, re.IGNORECASE):
      fix_v = self.TO_SINGULAR[m.group(4).lower()]
      issues.append((m.start(), "sv_quantifier", m.group(0), f"{m.group(1)} of {m.group(2)} {m.group(3)} {fix_v}"))
    for m in re.finditer(r"\b(each|every)\s+([A-Za-z]+)\s+(are|were|have)\b", prose, re.IGNORECASE):
      if m.group(2).lower() != "of":
        fix_v = self.TO_SINGULAR[m.group(3).lower()]
        issues.append((m.start(), "sv_quantifier", m.group(0), f"{m.group(1)} {m.group(2)} {fix_v}"))
    for m in re.finditer(
      r"\b(there)\s+(is|was)\s+(many|several|numerous|few|multiple|two|three|four|five|six|seven|eight|nine|ten|[2-9]|[1-9][0-9]+)\s+([A-Za-z]+)\b",
      prose, re.IGNORECASE,
    ):
      fix_v = self.TO_PLURAL[m.group(2).lower()]
      issues.append((m.start(), "sv_existential", m.group(0), f"{m.group(1)} {fix_v} {m.group(3)} {m.group(4)}"))
    for m in re.finditer(r"\b(there)\s+(are|were)\s+(a|an|one)\s+([A-Za-z]+)\b", prose, re.IGNORECASE):
      if m.group(4).lower() not in self.COLLECTIVE_QUANT:
        fix_v = self.TO_SINGULAR[m.group(2).lower()]
        issues.append((m.start(), "sv_existential", m.group(0), f"{m.group(1)} {fix_v} {m.group(3)} {m.group(4)}"))
    for m in re.finditer(r"\b(a\s+number\s+of\s+[A-Za-z]+)\s+(is|was|has)\b", prose, re.IGNORECASE):
      fix_v = self.TO_PLURAL[m.group(2).lower()]
      issues.append((m.start(), "sv_number_of", m.group(0), f"{m.group(1)} {fix_v}"))
    for m in re.finditer(r"\b(the\s+number\s+of\s+[A-Za-z]+)\s+(are|were|have)\b", prose, re.IGNORECASE):
      fix_v = self.TO_SINGULAR[m.group(2).lower()]
      issues.append((m.start(), "sv_number_of", m.group(0), f"{m.group(1)} {fix_v}"))
    if edition in ("apa-7", "chicago-18"):
      for m in re.finditer(r"\b(data)\s+(is|was|has|shows|suggests|indicates|demonstrates|reveals)\b", prose, re.IGNORECASE):
        fix_v = self.TO_PLURAL[m.group(2).lower()]
        issues.append((m.start(), "sv_data_plural", m.group(0), f"{m.group(1)} {fix_v}"))
    for m in re.finditer(
      r"\b(criteria|phenomena|analyses|hypotheses|theses|diagnoses|indices|appendices|alumni|fungi|bacteria|media)\s+"
      r"(is|was|has|shows|suggests|indicates|remains|appears)\b",
      prose, re.IGNORECASE,
    ):
      fix_v = self.TO_PLURAL[m.group(2).lower()]
      issues.append((m.start(), "sv_latin_plural", m.group(0), f"{m.group(1)} {fix_v}"))
    issues.sort(key=lambda item: (item[0], item[1], item[2]))
    findings = [{"rule": r, "span": sp, "suggestion": sg} for _, r, sp, sg in issues]
    return {"clean": len(findings) == 0, "finding_count": len(findings), "findings": findings, "resolved_edition": edition, "status": "valid", "task_id": wf}
  @staticmethod
  def _syllables_in_word(word: str) -> int:
    alpha = "".join(ch for ch in word.lower() if "a" <= ch <= "z")
    if len(alpha) <= 3:
      return 1
    trimmed = alpha[:-1] if (alpha.endswith("e") and not (alpha.endswith("le") and alpha[-3] not in "aeiouy")) else alpha
    clusters = 0
    in_vowel = False
    for ch in trimmed:
      if ch in "aeiouy":
        if not in_vowel:
          clusters += 1
          in_vowel = True
      else:
        in_vowel = False
    return max(1, clusters)
  def verify_readability_metrics(self, wf: str, rec: dict[str, Any]) -> dict[str, Any]:
    prose = _ascii_str(rec["text"], 4000)
    if prose is None:
      return _fail_obj(wf, "bad_text")
    cutoff = 35
    if "long_threshold" in rec:
      val = _bounded_int(rec["long_threshold"], 10, 80)
      if val is None:
        return _fail_obj(wf, "bad_threshold")
      cutoff = val
    token_re = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|[0-9]+(?:\.[0-9]+)?")
    sent_re = re.compile(r"[.!?]+(?=\s|$)")
    paragraphs = 0
    sent_lengths: list[int] = []
    vocab: set[str] = set()
    total_words = 0
    total_syllables = 0
    for block in prose.split("||"):
      cleaned = block.strip()
      if not cleaned:
        continue
      found_in_block = False
      for piece in sent_re.split(cleaned):
        words = token_re.findall(piece)
        if not words:
          continue
        found_in_block = True
        sent_lengths.append(len(words))
        total_words += len(words)
        for w in words:
          vocab.add(w.lower())
          total_syllables += self._syllables_in_word(w)
      if found_in_block:
        paragraphs += 1
    total_sents = len(sent_lengths)
    if total_words == 0 or total_sents == 0:
      return _fail_obj(wf, "no_words")
    wps_x10 = _half_even(10 * total_words, total_sents)
    spw_x100 = _half_even(100 * total_syllables, total_words)
    fk_x10 = _half_even(
      39 * total_words * total_words + 1180 * total_syllables * total_sents - 1559 * total_words * total_sents,
      10 * total_words * total_sents,
    )
    lex_bps = _half_even(10000 * len(vocab), total_words)
    long_idxs = [i for i, n in enumerate(sent_lengths, start=1) if n > cutoff]
    return {"avg_syllables_per_word_x100": spw_x100, "avg_words_per_sentence_x10": wps_x10, "fk_grade_x10": fk_x10, "lexical_diversity_bps": lex_bps, "long_sentences": long_idxs, "paragraph_count": paragraphs, "sentence_count": total_sents, "status": "valid", "task_id": wf, "word_count": total_words}
  def evaluate(self, wf: str, payload: Any) -> dict[str, Any]:
    req = _REQUIRED_BY_WORKFLOW[wf]
    allowed = set(req) | _OPTIONAL_BY_WORKFLOW.get(wf, frozenset())
    if payload is None:
      return _need_obj(wf, list(req))
    if type(payload) is not dict:
      return _fail_obj(wf, "bad_shape")
    for key in payload:
      if key not in allowed:
        return _fail_obj(wf, "bad_shape")
    absent = [k for k in req if k not in payload or payload[k] is None]
    if absent:
      return _need_obj(wf, absent)
    dispatch = {
      "acad-gram-article-agreement": self.verify_article_agreement, "acad-gram-punctuation-style": self.verify_punctuation_style,
      "acad-gram-number-rules": self.verify_number_rules, "acad-gram-heading-case": self.verify_heading_case,
      "acad-gram-acronym-audit": self.verify_acronym_audit, "acad-gram-passive-wordiness": self.verify_passive_wordiness,
      "acad-gram-sv-agreement": self.verify_sv_agreement, "acad-gram-readability-metrics": self.verify_readability_metrics,
    }
    return dispatch[wf](wf, payload)
_ORACLE = GrammarOracle()
VERIFIERS = set(_REQUIRED_BY_WORKFLOW.keys())

def _decode_bullet_value(raw_val: str) -> Any:
  trimmed = raw_val.strip()
  if trimmed == "null":
    return None
  if trimmed == "true":
    return True
  if trimmed == "false":
    return False
  if trimmed.startswith(('"', "[", "{")):
    try:
      return _decode_strict(trimmed)
    except Exception:
      return raw_val
  if len(trimmed) <= 30 and all(32 <= ord(c) <= 126 for c in trimmed):
    body = trimmed[1:] if trimmed.startswith("-") and len(trimmed) > 1 else trimmed
    if body and all("0" <= c <= "9" for c in body):
      if trimmed == "0" or (not trimmed.startswith("0") and not trimmed.startswith("-0")):
        return int(trimmed)
    if re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", trimmed):
      fv = float(trimmed)
      return fv if math.isfinite(fv) else raw_val
  return raw_val

def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
  """Parse an unstructured editorial memo back into (task_id, payload)."""
  if not isinstance(raw_text, str) or not raw_text.strip():
    return None, None
  lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
  if not lines:
    return None, None
  header = lines[0].strip()
  title: str | None = None
  for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
    if header.startswith(prefix):
      title = header[len(prefix):].strip()
      break
  if not title or title not in TITLE_TO_TASK:
    return None, None
  tid = TITLE_TO_TASK[title]
  non_empty = [ln for ln in lines[1:] if ln.strip()]
  if non_empty and not non_empty[0].startswith(("- ", "(", "Raw payload note: ")):
    entries = non_empty[1:]
  else:
    entries = non_empty
  if len(entries) == 1 and entries[0].strip() == "(no details provided)":
    return tid, None
  if len(entries) == 1 and entries[0].strip() == "(empty submission)":
    return tid, {}
  if len(entries) == 1 and entries[0].startswith("Raw payload note: "):
    tail = entries[0][len("Raw payload note: "):]
    try:
      return tid, _decode_strict(tail)
    except Exception:
      return tid, tail
  fields: dict[str, Any] = {}
  for ln in entries:
    if ln.startswith("- ") and ": " in ln:
      k, v = ln[2:].split(": ", 1)
      fields[k] = _decode_bullet_value(v)
  return tid, fields
_parse_memo = _parse_messy_memo

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
  tid, payload = _parse_messy_memo(raw_input)
  if tid is None or tid not in VERIFIERS:
    return None, None
  return tid, _ORACLE.evaluate(tid, payload)

def check_runtime(raw_input: str, output_text: str) -> list[str]:
  if not isinstance(output_text, str) or not output_text.strip():
    return ["FIX: malformed syntax."]
  try:
    parsed = _decode_strict(output_text.strip())
  except Exception:
    return ["FIX: malformed syntax."]
  if type(parsed) is not dict:
    return ["FIX: malformed syntax."]
  tid = parsed.get("task_id")
  if type(tid) is not str or tid not in VERIFIERS:
    if "workflow" in parsed and "fields" in parsed:
      bad_wf = parsed.get("workflow")
      if type(bad_wf) is not str or bad_wf not in VERIFIERS:
        return ["FIX: unknown workflow slug. Copy the exact workflow slug from the Subject-to-workflow table."]
      return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact types."]
    return ["FIX: bad tag."]
  expected_tid, expected_obj = compute_expected(raw_input)
  if expected_tid is None or expected_obj is None:
    return ["FIX: bad req."]
  if tid != expected_tid:
    return [f"FIX: wrong workflow slug ({tid}) on this memo heading; re-read the opening title line verbatim and choose a different exact workflow slug from the table."]
  if not _deep_same(parsed, expected_obj):
    _, raw_payload = _parse_messy_memo(raw_input)
    if raw_payload is None:
      return ["FIX: memo has (no details provided). Emit fields as JSON null (not an empty object)."]
    if isinstance(raw_payload, dict) and not raw_payload:
      return ["FIX: memo has (empty submission). Emit fields as empty JSON object {}."]
    hint = f" Memo has EXACTLY {len(raw_payload)} bullet(s)." if isinstance(raw_payload, dict) else ""
    if parsed.get("status") == "invalid" and parsed.get("error") == "bad_shape":
      if isinstance(raw_payload, dict) and any(v == "" or (isinstance(v, str) and not v.strip()) for v in raw_payload.values()):
        return [f"FIX: unexpected/renamed bullet key or mangled empty quoted string (keep key:\"\" cleanly with no extra comma).{hint} Copy only the exact bullet keys from the memo."]
      return [f"FIX: unexpected or renamed bullet key, or wrong container type.{hint} Copy only the exact bullet keys from the memo."]
    if parsed.get("status") == "needs_more_data":
      p_miss = parsed.get("missing")
      e_miss = expected_obj.get("missing")
      if expected_obj.get("status") != "needs_more_data" or (isinstance(p_miss, list) and isinstance(e_miss, list) and len(p_miss) > len(e_miss)):
        omitted = [k for k in p_miss if isinstance(k, str) and isinstance(raw_payload, dict) and k in raw_payload] if isinstance(p_miss, list) else []
        miss_str = f" Missing key(s): {', '.join(sorted(omitted))}." if omitted else ""
        return [f"FIX: omitted memo bullet(s).{hint}{miss_str} Include every bullet line from the memo verbatim (including null, empty, array, numeric, or unfamiliar values)."]
    if parsed.get("status") == "valid" and expected_obj.get("status") == "needs_more_data":
      return [f"FIX: unquoted null bullet was quoted as a string or an extra key was invented.{hint} Emit unquoted null as JSON null (never a string)."]
    if parsed.get("status") == "invalid" and expected_obj.get("status") == "valid":
      ec = parsed.get("error")
      if ec in ("bad_style", "bad_mode", "bad_min_uses", "bad_threshold"):
        return [f"FIX: validation error ({ec}): a short code or integer bullet was altered or mis-typed.{hint} Copy every bullet key and value verbatim with exact JSON types."]
      return [f"FIX: validation error ({ec}): remove any trailing or leading space you added inside the quotes, keep straight ASCII quotes only (no curly quotes or newlines), and copy every bullet value verbatim.{hint}"]
    if parsed.get("status") == "invalid" and expected_obj.get("status") == "invalid":
      ec = parsed.get("error")
      return [f"FIX: extracted payload triggered ({ec}) instead of matching the exact invalid bullet from the memo.{hint} Copy every bullet key, unfamiliar code, punctuation string, empty quoted string, and JSON type verbatim."]
    if parsed.get("status") == "valid" and expected_obj.get("status") == "invalid":
      if isinstance(raw_payload, dict):
        bad_cols = [k for k, v in raw_payload.items() if isinstance(v, (list, dict))]
        if bad_cols:
          return [f"FIX: bullet(s) {', '.join(sorted(bad_cols))} contain an unquoted JSON array or object that was wrapped in string quotes.{hint} Emit [...] as a JSON array and {{...}} as a JSON object (do NOT wrap them in quotes)."]
        bad_prims = [k for k, v in raw_payload.items() if type(v) in (int, float, bool)]
        if bad_prims:
          ks = ", ".join(sorted(bad_prims))
          return [f"FIX: bullet(s) {ks} are unquoted JSON number/boolean values, NOT strings.{hint} Output {ks} as bare unquoted JSON number/boolean literals matching the memo line."]
        pad_keys = [k for k, v in raw_payload.items() if isinstance(v, str) and (v == "" or v != v.strip())]
        if pad_keys:
          ks = ", ".join(sorted(pad_keys))
          return [f"FIX: bullet(s) {ks} are ALREADY-quoted empty or padded strings that were trimmed or double-quoted with extra escaped quotes.{hint} Output {ks} with ONE single pair of JSON quotes and preserve every space right inside those quotes."]
        ctrl_keys = [k for k, v in raw_payload.items() if isinstance(v, str) and any(ord(ch) < 32 or ord(ch) > 126 for ch in v)]
        if ctrl_keys:
          ks = ", ".join(sorted(ctrl_keys))
          return [f"FIX: bullet(s) {ks} contain an escaped control sequence or non-ASCII character that was stripped or changed.{hint} Keep every escape sequence verbatim inside the JSON string."]
      return [f"FIX: a bullet value or JSON type was silently auto-corrected.{hint} Copy every bullet value verbatim without fixing errors, trimming blanks, or changing types."]
    if parsed.get("status") == "valid" and expected_obj.get("status") == "valid":
      if parsed.get("resolved_edition") != expected_obj.get("resolved_edition"):
        return [f"FIX: edition code bullet disagrees with the memo.{hint} Copy the exact code bullet verbatim."]
      if "min_uses" in expected_obj and parsed.get("min_uses") != expected_obj.get("min_uses"):
        return [f"FIX: unquoted integer bullet disagrees with the memo.{hint} Copy the exact bare JSON integer."]
      if "paragraph_count" in expected_obj and parsed.get("paragraph_count") != expected_obj.get("paragraph_count"):
        return [f"FIX: paragraph separator || was dropped or altered.{hint} Copy every || separator and character verbatim."]
      if "word_count" in expected_obj and parsed.get("word_count") != expected_obj.get("word_count"):
        return [f"FIX: tokens were added, dropped, or changed while copying the memo body.{hint} Copy every token character-for-character."]
      if "long_sentences" in expected_obj and parsed.get("long_sentences") != expected_obj.get("long_sentences"):
        return [f"FIX: integer cutoff bullet disagrees with the memo.{hint} Copy the exact bare JSON integer."]
      if "finding_count" in expected_obj:
        p_cnt, e_cnt = parsed.get("finding_count"), expected_obj.get("finding_count")
        p_findings = parsed.get("findings")
        e_findings = expected_obj.get("findings")
        if type(p_cnt) is int and isinstance(p_findings, list) and isinstance(e_findings, list):
          p_odd_q = any(isinstance(f, dict) and f.get("span") == '"' for f in p_findings)
          e_odd_q = any(isinstance(f, dict) and f.get("span") == '"' for f in e_findings)
          if p_odd_q != e_odd_q:
            return [f"FIX: an escaped quote \\\" is missing or doubled inside your JSON string (a phrase ending in a quote needs \\\"\\\" as escaped quote plus closing JSON quote).{hint} Recount every straight quote in the memo and escape each one as \\\"."]
          if p_cnt < e_cnt:
            raw_t = raw_payload.get("text", "") if isinstance(raw_payload, dict) and isinstance(raw_payload.get("text"), str) else ""
            cues: list[str] = []
            if ".." in raw_t and "..." not in raw_t:
              cues.append("where the memo has EXACTLY two dots (..), emit two dots (..), NOT one dot (.) and NOT three dots (...)")
            elif any(x in raw_t for x in ("..", ",,", "??", "!!", ";;", "::")):
              cues.append("keep every doubled mark (such as .. ,, ?? !! ;; ::) with its exact count")
            if "  " in raw_t:
              cues.append("keep every consecutive pair of spaces verbatim")
            if raw_t.count("(") != raw_t.count(")") or raw_t.count("[") != raw_t.count("]"):
              cues.append("keep every unclosed ( or [ verbatim")
            extra_cue = f" Check carefully: {'; '.join(cues)}." if cues else ""
            return [f"FIX: you silently auto-corrected deliberate mistakes in the memo body instead of copying it verbatim.{hint}{extra_cue} Re-read the memo and copy EVERY character, space, quote, digit, and mark unchanged."]
          if p_cnt > e_cnt:
            return [f"FIX: an extra character (such as a doubled period, extra space, quote, or delimiter) was added while copying the memo body.{hint} Compare the ending, spaces, quotes, and delimiters character-by-character and remove what you added."]
          if p_findings != e_findings:
            return [f"FIX: quote/delimiter order, spacing, or wording inside the copied memo text disagrees with the memo.{hint} Copy every straight quote, comma, period, bracket, apostrophe, and space in the exact original order without swapping or fixing anything."]
      if "concise_text" in expected_obj and parsed.get("concise_text") != expected_obj.get("concise_text"):
        return [f"FIX: memo body was rewritten or shortened instead of copied verbatim.{hint} Copy every phrase and verb from the memo unchanged."]
      if "formatted" in expected_obj:
        return [f"FIX: original casing, spacing, or format bullet was altered.{hint} Copy every bullet verbatim without changing capitalization."]
    return [f"FIX: extracted payload disagrees with the memo bullets.{hint} Do NOT alter characters, spacing, quotes, or JSON types; copy every bullet key and value verbatim."]
  return []

def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
  runtime_errors = check_runtime(case_obj["input"], output_text)
  if runtime_errors:
    return runtime_errors
  actual = _decode_strict(output_text.strip())
  target = case_obj.get("expected")
  if type(target) is not dict or not _deep_same(actual, target):
    return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
  return []

def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser()
  parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
  parser.add_argument("--mode", choices=("runtime", "grade"))
  parser.add_argument("--case", required=True)
  parser.add_argument("--output", required=True)
  opts = parser.parse_args(argv)
  if opts.phase and opts.mode and opts.phase != opts.mode:
    print(f"FIX: conflicting phase ({opts.phase}) and --mode ({opts.mode}).")
    return 1
  stage = opts.mode or opts.phase
  if not stage:
    print("FIX: specify runtime or grade phase.")
    return 1
  case_data = _decode_strict(Path(opts.case).read_text(encoding="utf-8"))
  candidate = Path(opts.output).read_text(encoding="utf-8")
  errors = check_runtime(case_data["input"], candidate) if stage == "runtime" else check_grade(case_data, candidate)
  if errors:
    for msg in errors:
      print(msg)
    return 1
  print("PASS")
  return 0
if __name__ == "__main__":
  raise SystemExit(main())
