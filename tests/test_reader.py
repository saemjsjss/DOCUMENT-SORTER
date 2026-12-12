from datetime import date
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from docsorter.reader import InputError, check_inputs, list_inputs, read_case
from hklv_ocr.reading import TextLine
from tests.helpers import mrz

TODAY = date(2026, 12, 11)
A4_PT = (595, 842)  # Pillow writes 1 px = 1 pt at 72 dpi, so this renders 1240x1754 at 150 dpi


def make_pdf(path: Path, shades: list[int]) -> Path:
    imgs = [Image.new("RGB", A4_PT, (s, s, s)) for s in shades]
    imgs[0].save(path, "PDF", resolution=72, save_all=True, append_images=imgs[1:])
    return path


class FakeOcr:
    """Answers by page shade, so no model runs. Records (image height, y_offset) per call."""

    def __init__(self, by_shade: dict[int, list[str]]):
        self.by_shade = by_shade
        self.calls: list[tuple[int, int]] = []

    def __call__(self, rgb: np.ndarray, y_offset: int = 0) -> list[TextLine]:
        self.calls.append((rgb.shape[0], y_offset))
        texts = self.by_shade.get(int(round(float(rgb.mean()))), [])
        return [TextLine(text=t, score=0.99, box=(10, y_offset + 10 + 30 * i, 900, y_offset + 35 + 30 * i))
                for i, t in enumerate(texts)]


PASSPORT = ["PASSPORT", *mrz("KHAN", "RINA")]


def test_folder_order_passport_first(tmp_path):
    for name in ("b.pdf", "1 PASSPORT.pdf"):
        make_pdf(tmp_path / name, [200])
    for name in ("a.jpg", "2 PHOTO PASSPORT.jpg"):
        Image.new("RGB", (50, 50)).save(tmp_path / name)
    (tmp_path / "notes.txt").write_text("x")
    assert [f.name for f in list_inputs(tmp_path)] == ["1 PASSPORT.pdf", "2 PHOTO PASSPORT.jpg", "a.jpg", "b.pdf"]


def test_corrupt_pdf_raises_input_error(tmp_path):
    (tmp_path / "x.pdf").write_bytes(b"not a pdf")
    with pytest.raises(InputError, match="x.pdf"):
        check_inputs([tmp_path / "x.pdf"])


def test_unreadable_image_raises_input_error(tmp_path):
    (tmp_path / "y.jpg").write_bytes(b"not an image")
    with pytest.raises(InputError, match="y.jpg"):
        check_inputs([tmp_path / "y.jpg"])


def test_empty_folder_raises(tmp_path):
    with pytest.raises(InputError):
        check_inputs(list_inputs(tmp_path))


def test_check_inputs_counts_pages(tmp_path):
    make_pdf(tmp_path / "a.pdf", [10, 20, 30])
    Image.new("RGB", (50, 50)).save(tmp_path / "b.png")
    assert check_inputs(list_inputs(tmp_path)) == 4


def test_page1_reads_bottom_strip_only_when_passport(tmp_path):
    ocr = FakeOcr({100: PASSPORT, 150: ["BANK STATEMENT"]})
    case = read_case(make_pdf(tmp_path / "s.pdf", [100, 150]), ocr, today=TODAY)
    assert case.page1_is_passport
    strip_h, y0 = ocr.calls[0]
    page_h = strip_h + y0
    assert abs(page_h - 1754) <= 2 and y0 == int(page_h * 0.6)  # only the bottom 40% was read
    assert len(ocr.calls) == 2  # strip of page 1 + full page 2; page 1 is not read twice


def test_page1_not_passport_reads_full_page_and_flags(tmp_path):
    ocr = FakeOcr({100: ["BANK STATEMENT"]})
    case = read_case(make_pdf(tmp_path / "s.pdf", [100, 150, 160]), ocr, today=TODAY)
    assert not case.page1_is_passport
    assert len(ocr.calls) == 1 + 3


def test_big_photo_scaled_and_thumbnail_small(tmp_path):
    img = Image.new("RGB", (4000, 3000), (255, 255, 255))
    img.paste((0, 0, 0), (0, 0, 2000, 3000))  # a picture: half dark, half light (high contrast, no text)
    img.save(tmp_path / "p.jpg")
    case = read_case(tmp_path, FakeOcr({}), today=TODAY)
    r = case.pages[0]
    assert max(r.reading.width, r.reading.height) <= int(11.7 * 150)
    assert r.src.from_image and len(r.thumb_jpeg) < 40_000
    assert r.reading.blocks and r.reading.blocks[0].label == "image"  # text-less picture = photo candidate


def test_on_page_called_in_order(tmp_path):
    seen: list[int] = []
    read_case(make_pdf(tmp_path / "s.pdf", [10, 20, 30]), FakeOcr({}), on_page=lambda p: seen.append(p.reading.page_no),
              today=TODAY)
    assert seen == [1, 2, 3]


def test_sources_recorded(tmp_path):
    case = read_case(make_pdf(tmp_path / "s.pdf", [10, 20]), FakeOcr({}), today=TODAY)
    assert [(p.src.source.name, p.src.file_page, p.src.from_image) for p in case.pages] == [("s.pdf", 1, False),
                                                                                             ("s.pdf", 2, False)]


def test_missing_file_raises_input_error(tmp_path):
    with pytest.raises(InputError, match="nope.pdf"):
        check_inputs(list_inputs(tmp_path / "nope.pdf"))


def test_exif_rotated_photo_is_upright(tmp_path):
    img = Image.new("RGB", (400, 300), (255, 255, 255))  # stored landscape...
    img.paste((0, 0, 0), (0, 0, 200, 300))
    exif = Image.Exif()
    exif[0x0112] = 6  # ...shown portrait (rotate 90)
    img.save(tmp_path / "p.jpg", exif=exif)
    r = read_case(tmp_path, FakeOcr({}), today=TODAY).pages[0].reading
    assert r.height > r.width


def test_truncated_image_raises_input_error(tmp_path):
    Image.new("RGB", (800, 600), (10, 200, 30)).save(tmp_path / "good.jpg", quality=95)
    data = (tmp_path / "good.jpg").read_bytes()
    (tmp_path / "half.jpg").write_bytes(data[: len(data) // 2])
    with pytest.raises(InputError, match="half.jpg"):
        check_inputs([tmp_path / "half.jpg"])


def test_huge_pdf_page_rendered_at_capped_size(tmp_path):
    Image.new("RGB", (4000, 3000), (200, 200, 200)).save(tmp_path / "big.pdf", "PDF", resolution=72)  # 55x41 inch page
    r = read_case(tmp_path / "big.pdf", FakeOcr({}), today=TODAY).pages[0].reading
    assert max(r.width, r.height) <= int(14 * 150)
