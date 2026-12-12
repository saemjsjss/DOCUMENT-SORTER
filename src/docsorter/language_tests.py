"""Ported unchanged from the spike (spike-cpu-ocr/language_tests.py, 2026-12-11).

Tell English/Korean language test results apart: IELTS, TOEFL, PTE, TOPIK, CEFR certificate.

A page counts as a test result only when it names the test AND shows at least two parts of
that test's own report layout. A personal statement saying "my IELTS is 6.5" names the test
but has no report layout, so it is not taken for a result.

OCR often drops spaces ("TestReportForm"), so markers are matched on a squashed copy of the
text (capitals and digits only). Short markers that could hide inside longer words (ETS in
"TESTS") are matched as whole words on the normal text instead.

CEFR is checked last: IELTS, TOEFL and PTE reports all print a CEFR level too, so "CEFR" on a
page means a CEFR certificate only when no other test is recognised.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


def squash(text: str) -> str:
    return re.sub(r"[^A-Z0-9가-힣]", "", text.upper())


@dataclass(frozen=True)
class TestType:
    name: str
    names: tuple[str, ...]  # squashed: the test's own name (at least one needed)
    layout: tuple[str, ...]  # squashed: parts of its report layout (two needed)
    words: tuple[str, ...] = ()  # regexes on normal text, counted as layout
    name_words: tuple[str, ...] = ()  # regexes on normal text, counted as the name
    # Squashed: parts only the official report has (a CV can quote "Overall Band Score 6.0",
    # but not a candidate number or the verify line). At least one is needed.
    official: tuple[str, ...] = ()


TESTS = (
    TestType(
        "IELTS",
        names=("IELTS", "INTERNATIONALENGLISHLANGUAGETESTINGSYSTEM"),
        layout=("TESTREPORTFORM", "BANDSCORE", "OVERALLBAND", "CANDIDATENUMBER", "CENTRENUMBER",
                "IELTSORGVERIFY", "BRITISHCOUNCIL", "IDPIELTS", "IELTSACADEMIC", "GENERALTRAINING"),
        official=("TESTREPORTFORM", "CANDIDATENUMBER", "CENTRENUMBER", "IELTSORGVERIFY", "JOINTLYOWNED", "IDPIELTS"),
    ),
    TestType(
        "TOEFL",
        names=("TOEFL",),
        layout=("TESTTAKERSCOREREPORT", "EDUCATIONALTESTINGSERVICE", "MYBEST", "TOTALSCORE",
                "REGISTRATIONNUMBER", "APPOINTMENTNUMBER", "TOEFLIBT", "TOEFLITP", "TOEFLESSENTIALS", "ETSORG"),
        words=(r"\bETS\b",),
        official=("TESTTAKERSCOREREPORT", "EDUCATIONALTESTINGSERVICE", "REGISTRATIONNUMBER", "APPOINTMENTNUMBER", "ETSORG"),
    ),
    TestType(
        "PTE",
        names=("PEARSONTESTOFENGLISH", "PTEACADEMIC", "PTEGENERAL", "PTECORE"),
        layout=("SCOREREPORT", "OVERALLSCORE", "COMMUNICATIVESKILLS", "ENABLINGSKILLS", "TESTTAKERID",
                "SCOREREPORTCODE", "PEARSON", "REGISTRATIONID"),
        name_words=(r"\bPTE\b",),
        official=("SCOREREPORTCODE", "TESTTAKERID", "REGISTRATIONID", "COMMUNICATIVESKILLS", "ENABLINGSKILLS"),
    ),
    TestType(
        "TOPIK",
        names=("TOPIK", "TESTOFPROFICIENCYINKOREAN", "한국어능력시험"),
        layout=("NATIONALINSTITUTEFORINTERNATIONALEDUCATION", "NIIED", "SCOREREPORT", "성적증명서",
                "TOPIKII", "TOPIKI", "EXAMINEENUMBER", "REGISTRATIONNUMBER", "듣기", "읽기", "쓰기", "LEVEL"),
        official=("NATIONALINSTITUTEFORINTERNATIONALEDUCATION", "NIIED", "성적증명서", "EXAMINEENUMBER", "REGISTRATIONNUMBER"),
    ),
)

CEFR_NAMES = ("COMMONEUROPEANFRAMEWORK", "CEFR")
CEFR_LAYOUT = ("CERTIFICATE", "LEVEL", "LANGUAGECERT", "OXFORDTESTOFENGLISH", "CAMBRIDGEENGLISH",
               "LISTENING", "READING", "WRITING", "SPEAKING", "RESULT")
# Issuers of CEFR certificates, or a certificate's own wording.
CEFR_OFFICIAL = ("LANGUAGECERT", "OXFORDTESTOFENGLISH", "CAMBRIDGEENGLISH", "THISISTOCERTIFY", "HASACHIEVED", "CERTIFICATENUMBER")
CEFR_LEVEL = re.compile(r"\b(?:A1|A2|B1|B2|C1|C2)\b")


@dataclass(frozen=True)
class TestResult:
    test: str  # IELTS, TOEFL, PTE, TOPIK or CEFR
    evidence: tuple[str, ...]
    score: str  # the headline result as printed, or "" when not found


def _count(t: TestType, sq: str, text: str) -> tuple[bool, list[str]]:
    named = any(n in sq for n in t.names) or any(re.search(w, text) for w in t.name_words)
    found = [m for m in t.layout if m in sq] + [w for w in t.words if re.search(w, text)]
    return named, found


def detect(text: str) -> TestResult | None:
    sq = squash(text)
    best: tuple[int, TestType, list[str]] | None = None
    for t in TESTS:
        named, found = _count(t, sq, text)
        official = any(m in sq for m in t.official)
        if named and official and len(found) >= 2 and (best is None or len(found) > best[0]):
            best = (len(found), t, found)
    if best is not None:
        _, t, found = best
        return TestResult(t.name, tuple(found), headline_score(t.name, text))
    # CEFR certificate: the framework named, a level printed, and certificate layout.
    if any(n in sq for n in CEFR_NAMES) and CEFR_LEVEL.search(text):
        found = [m for m in CEFR_LAYOUT if m in sq]
        if len(found) >= 2 and any(m in sq for m in CEFR_OFFICIAL):
            return TestResult("CEFR", tuple(found), headline_score("CEFR", text))
    return None


# ---------- headline score (shown for review; never used to sort) ----------

def _ielts_round(x: float) -> float:
    whole, frac = divmod(x, 1)
    return whole + (0.0 if frac < 0.25 else 0.5 if frac < 0.75 else 1.0)


def _ielts_overall(text: str) -> str:
    """The table cells come out of OCR in any order. The overall band is the one of five band
    numbers that equals the rounded average of the other four (the IELTS rule)."""
    bands = [float(b) for b in re.findall(r"(?m)^\s*([0-9](?:\.[05])?)\s*$", text) if float(b) <= 9]
    for i in range(len(bands) - 4):
        five = bands[i : i + 5]
        for j, overall in enumerate(five):
            rest = five[:j] + five[j + 1 :]
            if _ielts_round(sum(rest) / 4) == overall:
                return f"Overall {overall:g} (sections {' '.join(f'{r:g}' for r in rest)})"
    return ""


def headline_score(test: str, text: str) -> str:
    level = CEFR_LEVEL.search(text)
    cefr = f", CEFR {level.group(0)}" if level else ""
    if test == "IELTS":
        s = _ielts_overall(text)
        return s + cefr if s else cefr.lstrip(", ")
    if test == "TOEFL":
        m = re.search(r"TOTAL\s*SCORE\D{0,20}(\d{2,3})", text, re.I)
        return (f"Total {m.group(1)}" if m else "") + cefr
    if test == "PTE":
        m = re.search(r"OVERALL\s*SCORE\D{0,20}(\d{2})", text, re.I)
        return (f"Overall {m.group(1)}" if m else "") + cefr
    if test == "TOPIK":
        m = re.search(r"(?:LEVEL|등급)\D{0,10}([1-6])", text, re.I) or re.search(r"([1-6])\s*급", text)
        return f"Level {m.group(1)}" if m else ""
    if test == "CEFR":
        return f"Level {level.group(0)}" if level else ""
    return ""
