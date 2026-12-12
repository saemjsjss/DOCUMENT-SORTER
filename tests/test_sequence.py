from docsorter.categories import Category as C
from docsorter.sequence import apply_continuations
from hklv_extract.classify import PageKind as K
from tests.helpers import page


def run(pages_kinds_cats):
    pages = [p for p, _, _ in pages_kinds_cats]
    kinds = [k for _, k, _ in pages_kinds_cats]
    cats = [c for _, _, c in pages_kinds_cats]
    return apply_continuations(pages, kinds, cats)


def test_trade_licence_absorbs_unreadable_original():
    assert run([(page("TRADE LICENSE"), K.TRADE_LICENSE, C.TRADE_LICENCE), (page("xx"), K.IGNORED, None)]) == [
        C.TRADE_LICENCE, C.TRADE_LICENCE]


def test_tin_does_not_absorb():
    assert run([(page("TIN"), K.TIN_CERTIFICATE, C.TRADE_LICENCE), (page("xx"), K.IGNORED, None)]) == [
        C.TRADE_LICENCE, None]


def test_bank_absorbs_transaction_page():
    assert run([(page("BANK"), K.BANK_SOLVENCY, C.BANK_STATEMENT), (page("Withdraw 500 Balance 900"), K.IGNORED, None)]
               ) == [C.BANK_STATEMENT, C.BANK_STATEMENT]


def test_bank_does_not_absorb_unrelated_page():
    assert run([(page("BANK"), K.BANK_SOLVENCY, C.BANK_STATEMENT), (page("hello"), K.IGNORED, None)]) == [
        C.BANK_STATEMENT, None]


def test_language_test_absorbs_score_page():
    assert run([(page("IELTS"), K.IGNORED, C.IELTS_TOPIK), (page("CEFR level C1"), K.IGNORED, None)]) == [
        C.IELTS_TOPIK, C.IELTS_TOPIK]


def test_statement_last_page_with_contact_stays_statement():
    assert run([(page("STATEMENT OF PURPOSE"), K.IGNORED, C.STATEMENT_STUDY_PLAN),
                (page("Phone 880 email a@gmail.com skills"), K.IGNORED, C.ID_CARD_CV)]) == [
        C.STATEMENT_STUDY_PLAN, C.STATEMENT_STUDY_PLAN]


def test_soft_absorbs_next_ignored_page():
    assert run([(page("CV"), K.IGNORED, C.ID_CARD_CV), (page("page two"), K.IGNORED, None)]) == [C.ID_CARD_CV,
                                                                                               C.ID_CARD_CV]


def test_soft_does_not_absorb_certificate():
    assert run([(page("x"), K.IGNORED, C.ECA), (page("CERTIFICATE of merit"), K.IGNORED, None)]) == [C.ECA, None]


def test_no_join_across_files():
    a = page("TRADE LICENSE").model_copy(update={"source_file": "trade.pdf"})
    b = page("xx").model_copy(update={"source_file": "transcript.jpg"})
    assert apply_continuations([a, b], [K.TRADE_LICENSE, K.IGNORED], [C.TRADE_LICENCE, None]) == [C.TRADE_LICENCE, None]
