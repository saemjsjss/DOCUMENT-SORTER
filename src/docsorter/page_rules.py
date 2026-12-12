"""One page -> a guess. Order follows the spike: PEERDOC signature, affidavit, language test,
spaceless rules, then the office's personal-paper and employment rules."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from hklv_extract.classify import PageKind, classify_page
from hklv_extract.text import find_labeled
from hklv_ocr.reading import PageReading

from .categories import Category
from .language_tests import TestResult, detect
from .owners import same_person
from .patterns import (ACADEMIC_ISSUER, ACADEMIC_PROOF, BANK_PROOF, BANK_SOLVENT, CERTIFY_HEAD, CV, ECA,
                       EMPLOY_HEAD, EMPLOY_WORDS, EXAM_CERT, MAJOR_EXAM, PERSONAL_WRITING, RECOMMEND, STATEMENT,
                       has, loose_cv, squash)

OWNED = {PageKind.NID, PageKind.DEATH_CERTIFICATE}

KIND_TO_CATEGORY: dict[PageKind, Category | None] = {
    PageKind.PASSPORT: Category.PASSPORT,
    PageKind.PHOTO: Category.PHOTO,
    PageKind.BIRTH_CERTIFICATE: Category.BIRTH_CERTIFICATE,
    PageKind.FRC: Category.FAMILY_CERT,
    PageKind.BANK_SOLVENCY: Category.BANK_STATEMENT,
    PageKind.BANK_STATEMENT: Category.BANK_STATEMENT,
    PageKind.TRADE_LICENSE: Category.TRADE_LICENCE,
    PageKind.EMPLOYMENT_CERTIFICATE: Category.TRADE_LICENCE,
    PageKind.TIN_CERTIFICATE: Category.TRADE_LICENCE,
    PageKind.TAX_CHALLAN: Category.INCOME_TAX,
    PageKind.TAX_ACKNOWLEDGEMENT: Category.INCOME_TAX,
    PageKind.TAX_CERTIFICATE: Category.INCOME_TAX,
    PageKind.E_APOSTILLE: Category.ACADEMIC_CERT,
    PageKind.ACADEMIC_CERTIFICATE: Category.ACADEMIC_CERT,
    PageKind.ACADEMIC_TRANSCRIPT: Category.ACADEMIC_CERT,
    PageKind.LANGUAGE_TEST: None,  # only language_tests.detect may call a page a test result
    PageKind.AFFIDAVIT: Category.AFFIDAVIT,
    PageKind.IGNORED: None,
    PageKind.NID: None,
    PageKind.DEATH_CERTIFICATE: None,
}

_EMPLOYEE = re.compile(
    r"CERTIFY\s+THAT\s+(?:MRS|MISS|MR|MS)?\.?\s*([A-Z][A-Z .]+?)(?:,|\s+(?:SON|DAUGHTER|S/O|D/O|IS|HAS|WAS)\b)")


@dataclass(frozen=True)
class PageGuess:
    kind: PageKind
    category: Category | None  # None: not sorted; for a NID / death page, owners decide
    test: TestResult | None


def _spaceless(t: str, cat: Category | None) -> Category | None:
    if cat is Category.ACADEMIC_CERT and has(t, *PERSONAL_WRITING):
        return None  # a CV / statement that only mentions SSC, HSC or a university
    if cat is not None or has(t, *PERSONAL_WRITING):
        return cat
    board = "BOARD" in t and has(t, r"NTERMEDIATE", r"ECHNICAL", r"ECHMICAL", r"ETHNICAL", r"ECONDAR", r"ETONDAR",
                                 r"MADRASA")
    poly = "POLYTECHNIC" in t
    if (has(t, *ACADEMIC_ISSUER) or board or poly) and (
            has(t, *ACADEMIC_PROOF)
            or (board or poly) and has(t, r"ROLLNO", r"REGISTRATIONNO", r"SERIALNO", r"DIPLOMAIN", r"DATEOFPA")):
        return Category.ACADEMIC_CERT
    if "BANK" in t and has(t, *BANK_PROOF) and has(t, *BANK_SOLVENT):
        return Category.BANK_STATEMENT
    return cat


def _office(t: str, kind: PageKind, cat: Category | None) -> tuple[Category | None, bool]:
    """Returns (category, is_employment_certificate)."""
    if cat not in (None, Category.ACADEMIC_CERT):
        return cat, kind == PageKind.EMPLOYMENT_CERTIFICATE
    if has(t, *RECOMMEND):
        return Category.RECOMMENDATION_LETTER, False
    if has(t, *STATEMENT):
        return Category.STATEMENT_STUDY_PLAN, False
    if has(t, *CV):
        return Category.ID_CARD_CV, False
    if has(t, *ECA) and not has(t, *EXAM_CERT) and (has(t, *CERTIFY_HEAD) or (has(t, r"CERTIFICATE") and not loose_cv(t))):
        return Category.ECA, False
    if loose_cv(t):
        return Category.ID_CARD_CV, False
    if cat is Category.ACADEMIC_CERT and kind != PageKind.E_APOSTILLE and not has(t, *MAJOR_EXAM):
        return Category.ECA, False  # a certificate, but not SSC/HSC/Alim/Dakhil/Diploma/degree
    if cat is None and has(t, r"THISISTOC\w{0,2}RTIFY", r"CERTIFICATE", r"PRESENTEDTO", r"AWARDEDTO") and has(t, *ECA):
        return Category.ECA, False
    if cat is None and has(t, *EMPLOY_HEAD) and has(t, *EMPLOY_WORDS):
        return Category.TRADE_LICENCE, True
    return cat, False


def employee_name(reading: PageReading) -> str:
    text = " ".join(ln.text for ln in reading.lines).upper()
    m = _EMPLOYEE.search(text)
    if m:
        return m.group(1).strip()
    found = find_labeled(reading, [r"(?<!Father's )(?<!Mother's )Name"])
    return found.value if found else ""


def guess_page(reading: PageReading, today: date, student_name: str = "") -> PageGuess:
    t = squash(reading)
    kind = classify_page(reading, today).kind
    if kind in OWNED and "AFFIDAVIT" in t:
        kind = PageKind.AFFIDAVIT
    test = detect("\n".join(ln.text for ln in reading.lines))
    if test is not None:
        return PageGuess(kind, Category.IELTS_TOPIK, test)
    if kind in OWNED:
        return PageGuess(kind, None, None)
    cat = _spaceless(t, KIND_TO_CATEGORY[kind])
    cat, employment = _office(t, kind, cat)
    if employment and same_person(employee_name(reading), student_name):
        cat = Category.ID_CARD_CV  # the student's own job, not the sponsor's (owner, 2026-12-11)
    return PageGuess(kind, cat, None)
