"""Input files -> PageReading per page, plus a small thumbnail. Fully offline, CPU only."""

from __future__ import annotations

import io
import re
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps, UnidentifiedImageError

from hklv_extract.classify import PageKind, classify_page
from hklv_ocr.reading import Barcode, LayoutBlock, PageReading, TextLine

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
MAX_PAGE_INCHES = 14  # a PDF page bigger than this (e.g. a photo saved at 72 dpi) is rendered smaller
MRZ_STRIP = 0.6  # page 1: read only the bottom 40%, where the passport MRZ lines are
THUMB_WIDTH = 160

OcrFn = Callable[..., list[TextLine]]  # called as ocr(rgb, y_offset)


class InputError(Exception):
    """An input the sorter cannot open. The message names the file."""


@dataclass(frozen=True)
class PageSource:
    source: Path
    file_page: int
    from_image: bool


@dataclass
class ReadPage:
    reading: PageReading
    src: PageSource
    thumb_jpeg: bytes
    seconds: float


@dataclass
class ReadCase:
    pages: list[ReadPage]
    page1_is_passport: bool


def _passport_first(f: Path) -> tuple[int, str]:
    stem = f.stem.upper()
    return (0 if "PASSPORT" in stem and not re.search("PHOTO|PICTURE", stem) else 1, f.name.upper())


def list_inputs(path: Path) -> list[Path]:
    if not path.is_dir():
        return [path]
    files = [p for p in path.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT | {".pdf"}]
    return sorted(files, key=_passport_first)


def check_inputs(files: list[Path]) -> int:
    """Open every file before any reading starts; return the total page count."""
    if not files:
        raise InputError("No PDF or image files found.")
    total = 0
    for f in files:
        if not f.is_file():
            raise InputError(f"{f.name} was not found.")
        if f.suffix.lower() == ".pdf":
            try:
                pdf = pdfium.PdfDocument(f)
            except pdfium.PdfiumError as e:
                raise InputError(f"Cannot open {f.name}: it is damaged or password-protected ({e}).") from e
            n = len(pdf)
            pdf.close()
            if n == 0:
                raise InputError(f"{f.name} has no pages.")
            total += n
        elif f.suffix.lower() in IMAGE_EXT:
            try:
                with Image.open(f) as im:
                    im.draft("RGB", (400, 400))  # decode a small version: catches truncated files cheaply
                    im.load()
            except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
                raise InputError(f"Cannot open {f.name}: it is not a readable image.") from e
            total += 1
        else:
            raise InputError(f"{f.name} is not a PDF or an image.")
    return total


def _render(files: list[Path], dpi: int) -> Iterator[tuple[PageSource, np.ndarray]]:
    for f in files:
        if f.suffix.lower() == ".pdf":
            pdf = pdfium.PdfDocument(f)
            try:
                for i in range(len(pdf)):
                    w_pt, h_pt = pdf[i].get_size()
                    scale = min(dpi / 72, MAX_PAGE_INCHES * dpi / max(w_pt, h_pt, 1))
                    img = pdf[i].render(scale=scale).to_pil().convert("RGB")
                    yield PageSource(f, i + 1, False), np.asarray(img)
            finally:
                pdf.close()
        else:
            img = open_upright(f)
            img.thumbnail((int(8.3 * dpi), int(11.7 * dpi)))  # phone photos: bring to page size
            yield PageSource(f, 1, True), np.asarray(img)


def open_upright(path: Path) -> Image.Image:
    """Open an image the way it is shown: phones store portrait shots sideways plus an EXIF tag."""
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


class OcrEngine:
    """RapidOCR (PP-OCRv4 mobile, ONNX) on the CPU."""

    def __init__(self, threads: int = 4):
        from rapidocr_onnxruntime import RapidOCR

        self._engine = RapidOCR(intra_op_num_threads=threads, inter_op_num_threads=1)

    def __call__(self, rgb: np.ndarray, y_offset: int = 0) -> list[TextLine]:
        result, _ = self._engine(rgb[:, :, ::-1].copy())  # RapidOCR expects BGR
        lines = []
        for box, text, score in result or []:
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            lines.append(TextLine(text=text, score=float(min(max(score, 0.0), 1.0)),
                                  box=(int(min(xs)), int(min(ys)) + y_offset, int(max(xs)), int(max(ys)) + y_offset)))
        return lines


def read_barcodes(rgb: np.ndarray) -> list[Barcode]:
    import zxingcpp

    out = []
    for r in zxingcpp.read_barcodes(rgb):
        p = r.position
        xs = [p.top_left.x, p.top_right.x, p.bottom_left.x, p.bottom_right.x]
        ys = [p.top_left.y, p.top_right.y, p.bottom_left.y, p.bottom_right.y]
        out.append(Barcode(format=str(r.format).split(".")[-1], text=r.text,
                           box=(min(xs), min(ys), max(xs), max(ys))))
    return out


def make_reading(page_no: int, src: PageSource, rgb: np.ndarray, lines: list[TextLine],
                 barcodes: list[Barcode]) -> PageReading:
    h, w = rgb.shape[:2]
    # A page with almost no text that is not blank holds a picture: a photo candidate.
    blocks = (LayoutBlock(label="image", box=(0, 0, w, h)),) if len(lines) < 3 and float(rgb.std()) > 25 else ()
    return PageReading(page_no=page_no, source_file=str(src.source), file_page=src.file_page,
                       from_image_file=src.from_image, width=w, height=h, lines=tuple(lines), blocks=blocks,
                       barcodes=tuple(barcodes))


def _thumb(rgb: np.ndarray) -> bytes:
    img = Image.fromarray(rgb)
    img.thumbnail((THUMB_WIDTH, THUMB_WIDTH * 2))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=70)
    return buf.getvalue()


def read_case(path: Path, ocr: OcrFn, dpi: int = 150, on_page: Callable[[ReadPage], None] | None = None,
              today: date | None = None) -> ReadCase:
    today = today or date.today()
    files = list_inputs(path)
    check_inputs(files)
    pages: list[ReadPage] = []
    page1_ok = True
    for n, (src, rgb) in enumerate(_render(files, dpi), start=1):
        t = time.perf_counter()
        reading = None
        if n == 1:
            y0 = int(rgb.shape[0] * MRZ_STRIP)
            strip = make_reading(n, src, rgb, ocr(rgb[y0:], y0), [])
            if classify_page(strip, today).kind == PageKind.PASSPORT:
                reading = strip
        if reading is None:
            reading = make_reading(n, src, rgb, ocr(rgb, 0), read_barcodes(rgb))
            if n == 1:
                page1_ok = classify_page(reading, today).kind == PageKind.PASSPORT
        page = ReadPage(reading=reading, src=src, thumb_jpeg=_thumb(rgb), seconds=time.perf_counter() - t)
        del rgb  # keep only the thumbnail: memory stays flat on long scans
        pages.append(page)
        if on_page:
            on_page(page)
    return ReadCase(pages=pages, page1_is_passport=page1_ok)
