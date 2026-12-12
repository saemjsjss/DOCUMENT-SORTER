from datetime import date

from docsorter.categories import Category
from docsorter.owners import same_person
from docsorter.page_rules import guess_page
from hklv_extract.classify import PageKind
from tests.helpers import page

D = date(2026, 12, 11)


def cat(*lines, student=""):
    return guess_page(page(*lines), D, student).category


def test_cv_quoting_ielts_is_not_a_test():
    assert cat("CURRICULUM VITAE", "IELTS 6.5", "Email: a@gmail.com") is Category.ID_CARD_CV


def test_ielts_report_is_language_test():
    g = guess_page(page("IELTS", "Test Report Form", "Candidate Number 123", "Overall Band Score 6.5", "British Council"), D)
    assert g.category is Category.IELTS_TOPIK and g.test is not None and g.test.test == "IELTS"


def test_board_certificate_garbled_is_academic():
    assert cat("BOARDOFINTERMEDIATEANDSECONDARYEDUCATION", "3ntermediate", "This is to certify that",
               "Roll No 123") is Category.ACADEMIC_CERT


def test_statement_mentioning_hsc_is_statement():
    assert cat("STATEMENT OF PURPOSE", "I passed HSC from Dhaka Board") is Category.STATEMENT_STUDY_PLAN


def test_recommendation_letter():
    assert cat("LETTER OF RECOMMENDATION", "I highly recommend her for admission") is Category.RECOMMENDATION_LETTER


def test_participation_certificate_is_eca():
    assert cat("CERTIFICATE OF PARTICIPATION", "This is to certify that", "Debate Competition") is Category.ECA


def test_academic_without_major_exam_is_eca():
    g = guess_page(page("Workshop Certificate Examination", "has passed", "This certificate is awarded"), D)
    assert g.kind is PageKind.ACADEMIC_CERTIFICATE and g.category is Category.ECA


def test_bank_solvency_spaceless():
    assert cat("SONALIBANKPLC", "ACCOUNTNO 123", "BALANCEASON 01/12/2026") is Category.BANK_STATEMENT


def test_affidavit_about_nid_is_affidavit():
    assert cat("NATIONAL ID CARD", "SWORNAFFIDAVITOF RINA KHAN") is Category.AFFIDAVIT


def test_nid_left_to_owners():
    g = guess_page(page("NATIONAL ID CARD", "Name: RINA KHAN"), D)
    assert g.kind is PageKind.NID and g.category is None


def test_sponsor_employment_goes_to_trade_licence():
    assert cat("TO WHOM IT MAY CONCERN", "This is to certify that Mr. KARIM UDDIN, son of",
               "is working as Manager since 2010", student="RINAKHAN") is Category.TRADE_LICENCE


def test_student_employment_goes_to_id_card_cv():
    assert cat("TO WHOM IT MAY CONCERN", "This is to certify that Ms. RINA KHAN, daughter of",
               "is working as Officer since 2024", student="RINAKHAN") is Category.ID_CARD_CV


def test_employment_without_student_name_goes_to_trade_licence():
    assert cat("TO WHOM IT MAY CONCERN", "This is to certify that Ms. RINA KHAN, daughter of",
               "is working as Officer since 2024") is Category.TRADE_LICENCE


def test_blank_is_not_sorted():
    assert cat() is None


def test_same_person_either_order():
    assert same_person("KHAN RINA", "RINAKHAN") and same_person("Md. Rina Khan", "RINAKHAN")
    assert not same_person("KARIM UDDIN", "RINAKHAN") and not same_person("", "RINAKHAN")
