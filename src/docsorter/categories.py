"""The fixed output categories. Numbers never change, so "6 FATHER NID" is file 6 for every student."""

from __future__ import annotations

from enum import Enum, IntEnum


class Category(IntEnum):
    PASSPORT = 1
    PHOTO = 2
    BIRTH_CERTIFICATE = 3
    STUDENT_NID = 4
    FAMILY_CERT = 5
    FATHER_NID = 6
    MOTHER_NID = 7
    FATHER_DEATH_CERT = 8
    MOTHER_DEATH_CERT = 9
    ACADEMIC_CERT = 10
    BANK_STATEMENT = 11
    TRADE_LICENCE = 12
    IELTS_TOPIK = 13
    AFFIDAVIT = 14
    ID_CARD_CV = 15
    INCOME_TAX = 16
    STATEMENT_STUDY_PLAN = 17
    ECA = 18
    RECOMMENDATION_LETTER = 19
    OTHERS = 20


LABELS: dict[Category, str] = {
    Category.PASSPORT: "Passport",
    Category.PHOTO: "Photo",
    Category.BIRTH_CERTIFICATE: "Birth Certificate",
    Category.STUDENT_NID: "Student NID",
    Category.FAMILY_CERT: "Family Cert",
    Category.FATHER_NID: "Father NID",
    Category.MOTHER_NID: "Mother NID",
    Category.FATHER_DEATH_CERT: "Father Death Cert",
    Category.MOTHER_DEATH_CERT: "Mother Death Cert",
    Category.ACADEMIC_CERT: "Academic Cert",
    Category.BANK_STATEMENT: "Bank Statement",
    Category.TRADE_LICENCE: "Trade Licence",
    Category.IELTS_TOPIK: "IELTS-TOPIK",
    Category.AFFIDAVIT: "Affidavit",
    Category.ID_CARD_CV: "ID Card-CV",
    Category.INCOME_TAX: "Income Tax",
    Category.STATEMENT_STUDY_PLAN: "Personal Statement-Study Plan",
    Category.ECA: "ECA",
    Category.RECOMMENDATION_LETTER: "Recommendation Letter",
    Category.OTHERS: "Others",
}
_BY_LABEL = {v: k for k, v in LABELS.items()}


def file_stem(c: Category) -> str:
    return f"{c.value} {LABELS[c].upper()}"


def from_label(label: str) -> Category:
    return _BY_LABEL[label]


class CheckReason(str, Enum):
    NOT_SORTED = "not sorted"
    OWNER_UNKNOWN = "owner unknown"


CHECK_FILE: dict[CheckReason, str] = {
    CheckReason.NOT_SORTED: "CHECK - NOT SORTED",
    CheckReason.OWNER_UNKNOWN: "CHECK - NID OWNER UNKNOWN",
}
