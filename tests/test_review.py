from pathlib import Path

from docsorter.categories import Category as C
from docsorter.categories import CheckReason
from docsorter.reader import PageSource
from docsorter.review import ReviewState
from docsorter.sorter import PageResult, SortResult


def pr(i, cat, check=None, group=None, order=None):
    return PageResult(index=i, src=PageSource(Path("s.pdf"), i + 1, False), thumb_jpeg=b"", lines=0, category=cat,
                      check=check, group=group, order=i if order is None else order)


def state(*pages):
    return ReviewState(SortResult(pages=list(pages), warnings=[], test_line="", student_name="RINA KHAN"))


def test_blocked_until_every_page_placed():
    st = state(pr(0, C.PASSPORT), pr(1, None, CheckReason.NOT_SORTED))
    assert st.blockers("A") == ["1 pages not sorted"]


def test_owner_unknown_blocks():
    st = state(pr(0, C.PASSPORT), pr(1, None, CheckReason.OWNER_UNKNOWN, group=0))
    assert st.blockers("A") == ["1 NID/death pages have no owner"]


def test_empty_name_blocks():
    assert "Type the student's name" in state(pr(0, C.PASSPORT)).blockers("  ")


def test_set_category_clears_check():
    st = state(pr(0, None, CheckReason.NOT_SORTED))
    st.set_category(0, C.ECA)
    assert st.pages[0].category is C.ECA and st.pages[0].check is None and st.blockers("A") == []


def test_whole_group_move():
    st = state(pr(0, C.PASSPORT), pr(1, None, CheckReason.OWNER_UNKNOWN, 0), pr(2, None, CheckReason.OWNER_UNKNOWN, 0))
    st.set_category(1, C.FATHER_NID, whole_group=True)
    assert [p.category for p in st.pages] == [C.PASSPORT, C.FATHER_NID, C.FATHER_NID]


def test_single_page_move_leaves_group():
    st = state(pr(0, C.STUDENT_NID, group=0), pr(1, C.STUDENT_NID, group=0))
    st.set_category(1, C.AFFIDAVIT)
    assert [p.category for p in st.pages] == [C.STUDENT_NID, C.AFFIDAVIT]


def test_remaining_to_others_never_automatic():
    st = state(pr(0, C.PASSPORT), pr(1, None, CheckReason.NOT_SORTED), pr(2, None, CheckReason.NOT_SORTED),
               pr(3, None, CheckReason.OWNER_UNKNOWN, 0))
    assert all(p.category is not C.OTHERS for p in st.pages)
    assert st.put_remaining_in_others() == 2
    assert st.blockers("A") == ["1 NID/death pages have no owner"]  # owners are never guessed into OTHERS


def test_move_within_file():
    st = state(pr(0, C.ACADEMIC_CERT), pr(1, C.PASSPORT), pr(2, C.ACADEMIC_CERT), pr(3, C.ACADEMIC_CERT))
    st.move_within_file(3, 0)
    acad = sorted((p for p in st.pages if p.category is C.ACADEMIC_CERT), key=lambda p: p.order)
    assert [p.index for p in acad] == [3, 0, 2]
    assert len({p.order for p in st.pages}) == 4


def test_files_summary():
    st = state(pr(0, C.ECA), pr(1, C.PASSPORT), pr(2, C.ECA))
    assert st.files() == [(C.PASSPORT, 1), (C.ECA, 2)]


def test_rotate_cycles():
    s = state(pr(0, C.PASSPORT))
    s.rotate(0)
    assert s.pages[0].rotation == 90
    for _ in range(3):
        s.rotate(0)
    assert s.pages[0].rotation == 0
