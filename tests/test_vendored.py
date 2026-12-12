import sys
from datetime import date

from hklv_extract.classify import PageKind, classify_page

from tests.helpers import mrz, page

D = date(2026, 12, 11)


def test_vendored_classify_reads_passport():
    c = classify_page(page("PEOPLE'S REPUBLIC OF BANGLADESH", "PASSPORT", *mrz("KHAN", "RINA")), D)
    assert c.kind is PageKind.PASSPORT


def test_blank_page_is_ignored():
    assert classify_page(page(), D).kind is PageKind.IGNORED


def test_peerdoc_not_on_path():
    assert not any("PEERDOC" in p for p in sys.path)
