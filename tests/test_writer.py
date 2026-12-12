from datetime import date
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from PIL import Image

from docsorter.categories import Category, CheckReason
from docsorter.reader import PageSource
from docsorter.sorter import PageResult
from docsorter.writer import folder_name, unique_folder, write_case

D = date(2026, 12, 11)


def one_page_pdf(path: Path, width: int = 595) -> Path:
    Image.new("RGB", (width, 842), (200, 200, 200)).save(path, "PDF", resolution=72)
    return path


def res(i: int, cat, src: Path, order: int | None = None, from_image=False, check=None) -> PageResult:
    return PageResult(index=i, src=PageSource(src, 1, from_image), thumb_jpeg=b"", lines=0, category=cat,
                      check=check if cat is None else None, group=None, order=i if order is None else order)


def pages_in(folder: Path) -> int:
    return sum(len(pdfium.PdfDocument(f)) for f in folder.glob("*.pdf"))


def test_folder_name_cleaned():
    assert folder_name('RINA: KHAN?. ', D) == "RINA KHAN 2026-12-11"


def test_folder_name_empty_raises():
    with pytest.raises(ValueError):
        folder_name(" ?* ", D)


def test_fixed_numbers_even_when_files_missing(tmp_path):
    a, b = one_page_pdf(tmp_path / "a.pdf"), one_page_pdf(tmp_path / "b.pdf")
    out = write_case([res(0, Category.PASSPORT, a), res(1, Category.FATHER_NID, b)], tmp_path / "out", "X 2026-12-11")
    assert sorted(p.name for p in out.iterdir()) == ["1 PASSPORT.pdf", "6 FATHER NID.pdf"]


def test_photo_also_jpg(tmp_path):
    img = tmp_path / "photo.jpg"
    Image.new("RGB", (300, 400), (10, 20, 30)).save(img)
    out = write_case([res(0, Category.PHOTO, img, from_image=True)], tmp_path / "out", "X")
    assert (out / "2 PHOTO.jpg").exists() and (out / "2 PHOTO.pdf").exists()


def test_photo_from_pdf_page_also_jpg(tmp_path):
    a, b = one_page_pdf(tmp_path / "a.pdf"), one_page_pdf(tmp_path / "b.pdf")
    out = write_case([res(0, Category.PHOTO, a), res(1, Category.PHOTO, b)], tmp_path / "out", "X")
    assert (out / "2 PHOTO.jpg").exists() and (out / "2 PHOTO (2).jpg").exists()


def test_pages_follow_order(tmp_path):
    orig, trans = one_page_pdf(tmp_path / "o.pdf", 300), one_page_pdf(tmp_path / "t.pdf", 500)
    out = write_case([res(0, Category.STUDENT_NID, orig, order=1), res(1, Category.STUDENT_NID, trans, order=0)],
                     tmp_path / "out", "X")
    doc = pdfium.PdfDocument(out / "4 STUDENT NID.pdf")
    assert [round(doc[i].get_width()) for i in range(2)] == [500, 300]


def test_page_count_preserved(tmp_path):
    srcs = [one_page_pdf(tmp_path / f"{i}.pdf") for i in range(5)]
    cats = [Category.PASSPORT, Category.ECA, Category.ECA, Category.OTHERS, Category.BANK_STATEMENT]
    out = write_case([res(i, c, s) for i, (c, s) in enumerate(zip(cats, srcs))], tmp_path / "out", "X")
    assert pages_in(out) == 5


def test_never_overwrites(tmp_path):
    a = one_page_pdf(tmp_path / "a.pdf")
    first = write_case([res(0, Category.PASSPORT, a)], tmp_path / "out", "X")
    second = write_case([res(0, Category.ECA, a)], tmp_path / "out", "X")
    assert second.name == "X (2)" and (first / "1 PASSPORT.pdf").exists()


def test_unique_folder(tmp_path):
    (tmp_path / "X").mkdir()
    (tmp_path / "X (2)").mkdir()
    assert unique_folder(tmp_path, "X").name == "X (3)"


def test_unsorted_refused(tmp_path):
    a = one_page_pdf(tmp_path / "a.pdf")
    with pytest.raises(ValueError):
        write_case([res(0, None, a, check=CheckReason.NOT_SORTED)], tmp_path / "out", "X")


def test_failure_leaves_no_partial(tmp_path, monkeypatch):
    a = one_page_pdf(tmp_path / "a.pdf")

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(pdfium.PdfDocument, "save", boom)
    root = tmp_path / "out"
    with pytest.raises(OSError):
        write_case([res(0, Category.PASSPORT, a)], root, "X")
    assert not root.exists() or list(root.iterdir()) == []


def test_check_files_only_with_allow_check(tmp_path):
    a, b = one_page_pdf(tmp_path / "a.pdf"), one_page_pdf(tmp_path / "b.pdf")
    out = write_case([res(0, None, a, check=CheckReason.NOT_SORTED), res(1, None, b, check=CheckReason.OWNER_UNKNOWN)],
                     tmp_path / "out", "X", allow_check=True)
    assert sorted(p.name for p in out.iterdir()) == ["CHECK - NID OWNER UNKNOWN.pdf", "CHECK - NOT SORTED.pdf"]


def test_image_page_saved_at_a4_size(tmp_path):
    img = tmp_path / "phone.jpg"
    Image.new("RGB", (4000, 3000), (10, 20, 30)).save(img)
    out = write_case([res(0, Category.ECA, img, from_image=True)], tmp_path / "out", "X")
    pg = pdfium.PdfDocument(out / "18 ECA.pdf")[0]
    assert max(pg.get_width(), pg.get_height()) <= 842 + 1


def _rendered_size(pdf_path: Path) -> tuple[int, int]:
    doc = pdfium.PdfDocument(pdf_path)
    img = doc[0].render(scale=0.2).to_pil()
    doc.close()
    return img.size


def test_rotated_pdf_page_saved_turned(tmp_path):
    src = one_page_pdf(tmp_path / "p.pdf")
    p = res(0, Category.PASSPORT, src)
    p.rotation = 90
    out = write_case([p], tmp_path / "out", folder_name("RINA KHAN", D))
    w, h = _rendered_size(out / "1 PASSPORT.pdf")
    assert w > h


def test_rotation_adds_to_existing_page_rotate(tmp_path):
    src = one_page_pdf(tmp_path / "p.pdf")
    doc = pdfium.PdfDocument(src)
    doc[0].set_rotation(90)
    doc.save(tmp_path / "r.pdf")
    doc.close()
    p = res(0, Category.PASSPORT, tmp_path / "r.pdf")
    p.rotation = 90
    out = write_case([p], tmp_path / "out", folder_name("RINA KHAN", D))
    saved = pdfium.PdfDocument(out / "1 PASSPORT.pdf")
    assert saved[0].get_rotation() == 180
    saved.close()


def test_rotated_image_page_saved_turned(tmp_path):
    img = tmp_path / "a.png"
    Image.new("RGB", (400, 800), (90, 90, 90)).save(img)
    p = res(0, Category.PHOTO, img, from_image=True)
    p.rotation = 270
    out = write_case([p], tmp_path / "out", folder_name("RINA KHAN", D))
    w, h = _rendered_size(out / "2 PHOTO.pdf")
    assert w > h
    jw, jh = Image.open(out / "2 PHOTO.jpg").size
    assert jw > jh


def test_replace_swaps_the_old_folder(tmp_path):
    a = one_page_pdf(tmp_path / "a.pdf")
    first = write_case([res(0, Category.PASSPORT, a)], tmp_path / "out", "X")
    second = write_case([res(0, Category.ECA, a)], tmp_path / "out", "X", replace=first)
    assert second == first
    assert sorted(p.name for p in second.iterdir()) == ["18 ECA.pdf"]
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["X"]


def test_replace_keeps_old_folder_when_writing_fails(tmp_path, monkeypatch):
    a = one_page_pdf(tmp_path / "a.pdf")
    first = write_case([res(0, Category.PASSPORT, a)], tmp_path / "out", "X")
    a.unlink()
    with pytest.raises(FileNotFoundError):
        write_case([res(0, Category.ECA, a)], tmp_path / "out", "X", replace=first)
    assert sorted(p.name for p in first.iterdir()) == ["1 PASSPORT.pdf"]
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["X"]


def test_replace_of_missing_folder_just_writes(tmp_path):
    a = one_page_pdf(tmp_path / "a.pdf")
    gone = tmp_path / "out" / "OLD"
    out = write_case([res(0, Category.PASSPORT, a)], tmp_path / "out", "X", replace=gone)
    assert out.name == "X" and (out / "1 PASSPORT.pdf").exists()


def test_replace_puts_old_folder_back_when_final_rename_fails(tmp_path, monkeypatch):
    import docsorter.writer as mod

    a = one_page_pdf(tmp_path / "a.pdf")
    first = write_case([res(0, Category.PASSPORT, a)], tmp_path / "out", "X")

    def boom(root, name):
        raise PermissionError("locked")

    monkeypatch.setattr(mod, "unique_folder", boom)
    with pytest.raises(PermissionError):
        write_case([res(0, Category.ECA, a)], tmp_path / "out", "X", replace=first)
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["X"]
    assert sorted(p.name for p in first.iterdir()) == ["1 PASSPORT.pdf"]
