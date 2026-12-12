from datetime import date

from docsorter.categories import Category, CheckReason
from docsorter.sorter import sort_case
from tests.helpers import case_of, mrz, page
from tests.test_owners import death_cert, nid_original, nid_translation

D = date(2026, 12, 11)


def passport():
    return page("PASSPORT", *mrz("KHAN", "RINA"))


def test_sideways_or_blank_page_is_check_not_sorted():
    r = sort_case(case_of(passport(), page()), D)
    assert r.pages[1].category is None and r.pages[1].check is CheckReason.NOT_SORTED
    assert "1 pages not sorted" in r.warnings


def test_nid_group_gets_owner_category():
    r = sort_case(case_of(passport(), nid_translation("RINA KHAN"), nid_original()), D)
    assert [p.category for p in r.pages] == [Category.PASSPORT, Category.STUDENT_NID, Category.STUDENT_NID]
    assert r.pages[1].group == r.pages[2].group is not None


def test_unknown_owner_is_check_owner_unknown():
    r = sort_case(case_of(passport(), nid_translation("RINA KHAN"), page("STATEMENT OF ACCOUNT"),
                          nid_translation("AAAA BBBB"), page("STATEMENT OF ACCOUNT"), nid_translation("CCCC DDDD")), D)
    assert r.pages[3].check is CheckReason.OWNER_UNKNOWN and r.pages[3].category is None


def test_translation_ordered_before_original():
    r = sort_case(case_of(passport(), nid_original("RINA KHAN"), nid_translation("RINA KHAN")), D)
    assert r.pages[2].order < r.pages[1].order
    assert sorted(p.order for p in r.pages) == [0, 1, 2]


def test_page1_warning():
    r = sort_case(case_of(page("STATEMENT OF ACCOUNT"), page1_is_passport=False), D)
    assert r.warnings[0] == "Page 1 is not a passport - check the scan order"


def test_test_line():
    r = sort_case(case_of(passport(), page("IELTS", "Test Report Form", "Candidate Number 123", "Overall Band Score",
                                           "British Council", "6.5", "6.0", "7.0", "6.5", "6.5")), D)
    assert r.test_line.startswith("IELTS: ")


def test_student_name_from_passport():
    assert sort_case(case_of(passport()), D).student_name == "RINA KHAN"


def test_two_death_certs_for_one_parent_warn():
    r = sort_case(case_of(page("BIRTH REGISTRATION NUMBER 1", "Father's Name: KARIM KHAN"), death_cert("KARIM KHAN"),
                          page("STATEMENT OF ACCOUNT"), death_cert("KARIM KHAN")), D)
    assert any("Two documents claim the father" in w for w in r.warnings)


def test_every_page_has_exactly_one_result():
    case = case_of(passport(), page(), nid_translation("RINA KHAN"), nid_original(), page("hello"))
    r = sort_case(case, D)
    assert [p.index for p in r.pages] == list(range(len(case.pages)))
    assert all((p.category is None) == (p.check is not None) for p in r.pages)


def test_owner_unknown_page_not_taken_by_neighbour():
    r = sort_case(case_of(passport(), nid_translation("RINA KHAN"), page("STATEMENT OF ACCOUNT"),
                          nid_translation("AAAA BBBB"), page("TRADE LICENSE", "Name of Licensee Holder"),
                          nid_translation("CCCC DDDD")), D)
    assert r.pages[5].check is CheckReason.OWNER_UNKNOWN and r.pages[5].category is None
