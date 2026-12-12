from datetime import date

from docsorter.categories import Category
from docsorter.owners import NidGroup, display_name, group_and_assign, group_category, reference_names
from docsorter.page_rules import guess_page
from hklv_extract.classify import classify_page
from tests.helpers import mrz, page

D = date(2026, 12, 11)
FILLER = [f"translation line {i}" for i in range(30)]


def nid_translation(name, father=None, mother=None):
    lines = ["NATIONAL ID CARD", "English translation", f"Name: {name}"]
    lines += [f"Father: {father}"] if father else []
    lines += [f"Mother: {mother}"] if mother else []
    return page(*lines, *FILLER)


def nid_original(name=None):
    return page("NATIONAL ID CARD", *([f"Name: {name}"] if name else []), "ID NO 1990123456", "Blood Group B+")


def death_cert(name):
    return page("DEATH CERTIFICATE", "Death Registration Number 123", f"Name: {name}", "Date of Death 01/01/2020")


def passport():
    return page("PASSPORT", *mrz("KHAN", "RINA"))


def run(*pages):
    readings = list(pages)
    classes = [classify_page(p, D) for p in readings]
    refs = reference_names(readings, classes)
    guesses = [guess_page(p, D) for p in readings]
    groups, warnings = group_and_assign(readings, guesses, refs)
    return groups, warnings, refs, classes


def test_translation_then_original_is_one_group():
    groups, *_ = run(passport(), nid_translation("RINA KHAN"), nid_original())
    assert [(g.pages, g.owner) for g in groups] == [([1, 2], "student")]


def test_original_before_translation_merges():
    groups, *_ = run(passport(), nid_original("RINA KHAN"), nid_translation("RINA KHAN"))
    assert [(g.pages, g.owner) for g in groups] == [([1, 2], "student")]


def test_parents_learned_from_student_nid():
    groups, _, refs, _ = run(passport(), nid_translation("RINA KHAN", "KARIM KHAN", "SALMA BEGUM"), nid_original(),
                             nid_translation("KARIM KHAN"), nid_original())
    assert [g.owner for g in groups] == ["student", "father"]
    assert refs["father"] == "KARIMKHAN" and refs["mother"] == "SALMABEGUM"


def test_last_unknown_goes_to_missing_person():
    groups, *_ = run(passport(), nid_translation("RINA KHAN", "KARIM KHAN", "SALMA BEGUM"), nid_original(),
                     nid_translation("KARIM KHAN"), nid_original(), nid_translation("XXXX YYYYYYY"), nid_original())
    assert [g.owner for g in groups] == ["student", "father", "mother"]


def test_death_cert_never_student():
    groups, *_ = run(page("BIRTH REGISTRATION NUMBER 123"), death_cert("ZZZZ QQQQ"))
    assert [g.owner for g in groups] == ["unknown"] and groups[0].death


def test_parent_with_nid_and_death_cert():
    groups, *_ = run(passport(), nid_translation("RINA KHAN", "KARIM KHAN", "SALMA BEGUM"), nid_original(),
                     nid_translation("KARIM KHAN"), nid_original(), death_cert("KARIM KHAN"))
    assert [g.owner for g in groups] == ["student", "father", "father"]
    assert group_category(groups[1]) is Category.FATHER_NID
    assert group_category(groups[2]) is Category.FATHER_DEATH_CERT


def test_four_documents_warns():
    _, warnings, *_ = run(passport(), *[nid_translation(n) for n in ("A B", "C D", "E F", "G H")])
    assert any("4 NID/death documents" in w for w in warnings)


def test_two_claim_same_person_warns():
    _, warnings, *_ = run(passport(), nid_translation("RINA KHAN"), page("STATEMENT OF ACCOUNT"), nid_translation("RINA KHAN"))
    assert any("Two documents claim the student" in w for w in warnings)


def test_group_category_unknown_is_none():
    assert group_category(NidGroup(pages=[0], owner="unknown", death=False)) is None
    assert group_category(NidGroup(pages=[0], owner="student", death=False)) is Category.STUDENT_NID
    assert group_category(NidGroup(pages=[0], owner="mother", death=True)) is Category.MOTHER_DEATH_CERT


def test_display_name_from_mrz():
    _, _, _, classes = run(passport())
    assert display_name(classes) == "RINA KHAN"


def test_nid_pairing_stops_at_file_boundary():
    t = nid_translation("RINA KHAN").model_copy(update={"source_file": "a.pdf"})
    o = nid_original().model_copy(update={"source_file": "b.pdf"})
    groups, *_ = run(passport(), t, o)
    assert [g.pages for g in groups] == [[1], [2]]


def test_nid_merge_stops_at_file_boundary():
    o = nid_original("RINA KHAN").model_copy(update={"source_file": "a.pdf"})
    t = nid_translation("RINA KHAN").model_copy(update={"source_file": "b.pdf"})
    groups, *_ = run(passport(), o, t)
    assert [g.pages for g in groups] == [[1], [2]]
