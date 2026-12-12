"""Scan-order rules between neighbouring pages (the spike's continuation passes, same order)."""

from __future__ import annotations

from hklv_extract.classify import PageKind
from hklv_ocr.reading import PageReading

from .categories import Category
from .patterns import CV, has, squash

SOFT = {Category.ID_CARD_CV, Category.STATEMENT_STUDY_PLAN, Category.RECOMMENDATION_LETTER, Category.ECA}


def apply_continuations(readings: list[PageReading], kinds: list[PageKind],
                        cats: list[Category | None]) -> list[Category | None]:
    out = list(cats)
    n = len(out)
    # Never join pages across two different input files (spec 6.1).
    same = [k > 0 and readings[k].source_file == readings[k - 1].source_file for k in range(n)]
    # Trade licence: translation then original. An unsorted page right after it is its original.
    for k in range(1, n):
        if same[k] and out[k] is None and out[k - 1] is Category.TRADE_LICENCE and kinds[k - 1] != PageKind.TIN_CERTIFICATE:
            out[k] = Category.TRADE_LICENCE
    for k in range(1, n):
        if not same[k]:
            continue
        t = squash(readings[k])
        if out[k] is None and out[k - 1] is Category.BANK_STATEMENT and has(
                t, r"WITHDRAW", r"DEPOSIT", r"BALANCE", r"DEBIT", r"CREDIT"):
            out[k] = Category.BANK_STATEMENT
        if out[k] is None and out[k - 1] is Category.IELTS_TOPIK and has(
                t, r"CEFR", r"IELTS", r"ENGLISHSCORE", r"TOPIK", r"TOEFL", r"BAND"):
            out[k] = Category.IELTS_TOPIK
    # A statement's last page often ends with the student's phone and e-mail: still the statement.
    for k in range(1, n):
        if same[k] and out[k] is Category.ID_CARD_CV and out[k - 1] is Category.STATEMENT_STUDY_PLAN and not has(
                squash(readings[k]), *CV):
            out[k] = out[k - 1]
    # Multi-page personal papers (CV page 2, statement page 2, more ECA certificates).
    for k in range(1, n):
        if (same[k] and out[k] is None and out[k - 1] in SOFT and kinds[k] == PageKind.IGNORED
                and not has(squash(readings[k]), r"CERTIF")):
            out[k] = out[k - 1]
    return out
