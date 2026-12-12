"""Synthetic pages for tests. No real student data ever goes in this repo."""

from __future__ import annotations

from hklv_ocr.reading import Barcode, LayoutBlock, PageReading, TextLine

W, H = 1240, 1754  # A4 at 150 dpi


def page(*lines: str, n: int = 1, barcodes: tuple[str, ...] = (), picture: bool = False) -> PageReading:
    text_lines = tuple(
        TextLine(text=t, score=0.99, box=(50, 50 + 40 * i, 50 + 20 * max(len(t), 1), 80 + 40 * i))
        for i, t in enumerate(lines)
    )
    blocks = (LayoutBlock(label="image", box=(0, 0, W, H)),) if picture else ()
    codes = tuple(Barcode(format="QRCode", text=b, box=(0, 0, 10, 10)) for b in barcodes)
    return PageReading(page_no=n, source_file="synthetic.pdf", file_page=n, from_image_file=False,
                       width=W, height=H, lines=text_lines, blocks=blocks, barcodes=codes)


def _cd(s: str) -> str:
    vals = {**{str(d): d for d in range(10)}, **{chr(65 + i): 10 + i for i in range(26)}, "<": 0}
    return str(sum(vals[c] * w for c, w in zip(s, [7, 3, 1] * 20)) % 10)


def mrz(surname: str, given: str, number: str = "A12345678", dob: str = "000101",
        expiry: str = "300101", sex: str = "F") -> tuple[str, str]:
    """A valid TD3 passport MRZ (check digits computed) for a fictitious person."""
    l1 = f"P<BGD{surname.replace(' ', '<')}<<{given.replace(' ', '<')}".ljust(44, "<")[:44]
    personal = "<" * 14
    l2 = (number + _cd(number) + "BGD" + dob + _cd(dob) + sex + expiry + _cd(expiry) + personal + _cd(personal))
    composite = l2[0:10] + l2[13:20] + l2[21:43]
    return l1, l2 + _cd(composite)


def case_of(*pages: PageReading, page1_is_passport: bool = True):
    """Wrap synthetic pages as a ReadCase (dummy sources, empty thumbnails); page numbers set by position."""
    from pathlib import Path

    from docsorter.reader import PageSource, ReadCase, ReadPage

    out = []
    for i, p in enumerate(pages):
        p = p.model_copy(update={"page_no": i + 1, "file_page": i + 1})
        out.append(ReadPage(reading=p, src=PageSource(Path("synthetic.pdf"), i + 1, False), thumb_jpeg=b"", seconds=0.0))
    return ReadCase(pages=out, page1_is_passport=page1_is_passport)
