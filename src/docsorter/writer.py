"""Save one student's sorted pages: fixed-numbered category PDFs, plus the photo as a JPG."""

from __future__ import annotations

import io
import re
import shutil
import tempfile
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

from .reader import open_upright
from .categories import CHECK_FILE, Category, CheckReason, file_stem
from .sorter import PageResult

PHOTO_DPI = 200
A4_INCHES = (8.27, 11.69)


def default_root() -> Path:
    return Path.home() / "Documents" / "Sorted Students"


def folder_name(student: str, today: date) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", student or "")
    name = re.sub(r"\s+", " ", name).strip().rstrip(". ").strip()
    if not name:
        raise ValueError("The student's name is empty.")
    return f"{name} {today.isoformat()}"


def unique_folder(root: Path, name: str) -> Path:
    candidate = root / name
    n = 2
    while candidate.exists():
        candidate = root / f"{name} ({n})"
        n += 1
    return candidate


def _turned(img: Image.Image, rotation: int) -> Image.Image:
    return img.rotate(-rotation, expand=True) if rotation % 360 else img


def _image_pdf(path: Path, rotation: int = 0) -> pdfium.PdfDocument:
    """An image as one PDF page no bigger than A4 (Pillow's default 72 dpi makes a phone photo 55 inches wide)."""
    img = _turned(open_upright(path), rotation)
    w, h = img.size
    short, long_ = A4_INCHES
    page_w, page_h = (long_, short) if w > h else (short, long_)  # landscape photo -> landscape A4
    dpi = max(w / page_w, h / page_h, 72)
    buf = io.BytesIO()
    img.save(buf, format="PDF", resolution=dpi)
    return pdfium.PdfDocument(buf.getvalue())


def write_case(pages: Sequence[PageResult], root: Path, name: str, allow_check: bool = False,
               replace: Path | None = None) -> Path:
    """Write into a hidden folder, then rename it into place. `replace` is a folder this app saved
    earlier for the same student: it is swapped out only after the new copy is complete."""
    if not allow_check and any(p.category is None for p in pages):
        raise ValueError("unsorted pages")
    groups: dict[str, list[PageResult]] = {}
    for p in sorted(pages, key=lambda p: p.order):
        if p.category is not None:
            key = file_stem(p.category)
        else:
            key = CHECK_FILE[p.check or CheckReason.NOT_SORTED]
        groups.setdefault(key, []).append(p)

    root.mkdir(parents=True, exist_ok=True)
    partial = Path(tempfile.mkdtemp(prefix=f".{name}.partial-", dir=root))
    sources: dict[Path, pdfium.PdfDocument] = {}
    try:
        for stem, items in groups.items():
            out = pdfium.PdfDocument.new()
            for p in items:
                if p.src.from_image:
                    part = _image_pdf(p.src.source, p.rotation)
                    out.import_pages(part)
                    part.close()
                else:
                    doc = sources.get(p.src.source)
                    if doc is None:
                        doc = sources[p.src.source] = pdfium.PdfDocument(p.src.source)
                    out.import_pages(doc, [p.src.file_page - 1])
                    if p.rotation % 360:
                        page = out[len(out) - 1]
                        page.set_rotation((page.get_rotation() + p.rotation) % 360)
            out.save(partial / f"{stem}.pdf")
            out.close()
            if items[0].category is Category.PHOTO:
                for n, p in enumerate(items, start=1):
                    jpg = partial / (f"{stem}.jpg" if n == 1 else f"{stem} ({n}).jpg")
                    if p.src.from_image:
                        _turned(open_upright(p.src.source), p.rotation).save(jpg, "JPEG", quality=92)
                    else:
                        doc = sources.get(p.src.source) or pdfium.PdfDocument(p.src.source)
                        sources[p.src.source] = doc
                        _turned(doc[p.src.file_page - 1].render(scale=PHOTO_DPI / 72).to_pil().convert("RGB"),
                                p.rotation).save(jpg, "JPEG", quality=92)
        for doc in sources.values():
            doc.close()
        sources.clear()
        old = None
        if replace is not None and replace.is_dir():
            old = replace.with_name(f".{replace.name}.old-{partial.name.rsplit('-', 1)[-1]}")
            replace.rename(old)  # fails if a file in it is open: the saved copy stays as it was
        try:
            final = unique_folder(root, name)
            partial.rename(final)
        except BaseException:
            if old is not None:
                old.rename(replace)
            raise
        if old is not None:
            shutil.rmtree(old, ignore_errors=True)
        return final
    except BaseException:
        for doc in sources.values():
            doc.close()
        shutil.rmtree(partial, ignore_errors=True)
        raise
