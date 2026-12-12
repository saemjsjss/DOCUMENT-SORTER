"""What the review page calls (through pywebview's js_api, or the dev bridge). JSON-safe in and out."""

from __future__ import annotations

import base64
import io
import os
import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pypdfium2 as pdfium

from . import __version__
from .categories import LABELS, Category
from .page_rules import guess_page
from .reader import InputError, OcrEngine, OcrFn, ReadPage, check_inputs, list_inputs, open_upright, read_case
from .review import ReviewState
from .settings import load_settings, save_settings
from .sorter import sort_case
from .writer import default_root, folder_name, write_case

PUBLIC = ("categories", "pick_input", "start", "state", "page_image", "set_category", "move_within_file",
          "put_remaining_in_others", "save", "open_folder", "about",
          "save_root", "set_save_root", "pick_save_root", "cancel", "has_unsaved", "rotate", "clear")
VIEW_DPI = 110


class _Cancelled(Exception):
    """Raised from the page callback to stop reading when staff press Cancel."""


def _data_url(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")


class Api:
    def __init__(self, ocr_factory: Callable[[], OcrFn] = OcrEngine, today: Callable[[], date] = date.today,
                 root: Path | None = None, settings_file: Path | None = None):
        self._ocr_factory = ocr_factory
        self._today = today
        self._settings_file = settings_file
        saved = load_settings(settings_file).get("save_root") if settings_file else None
        self._root = root or (Path(saved) if isinstance(saved, str) and saved.strip() else default_root())
        self._lock = threading.Lock()
        self._running = False
        self._cancel = False
        self._dirty = False
        self._reset()

    def _reset(self) -> None:
        self._total = 0
        self._provisional: list[dict] = []
        self._read_pages: list[ReadPage] = []
        self._review: ReviewState | None = None
        self._error: str | None = None
        self._finished = False
        self._saved_to: Path | None = None  # the folder this student was last saved to
        self._saved_name = ""

    def about(self) -> dict:
        return {"version": __version__, "save_root": self.save_root()}

    # ---- save folder ----
    def save_root(self) -> str:
        return str(self._root)

    def set_save_root(self, path: str) -> dict:
        path = (path or "").strip()
        if not path:
            return {"error": "Choose a folder."}
        p = Path(path)
        if p.exists() and not p.is_dir():
            return {"error": f"{path} is a file, not a folder."}
        self._root = p
        if self._settings_file:
            data = load_settings(self._settings_file)
            data["save_root"] = str(p)
            try:
                save_settings(self._settings_file, data)
            except OSError as e:
                return {"error": f"Folder chosen, but it could not be remembered: {e}"}
        return {"save_root": str(p)}

    def pick_save_root(self) -> dict | None:
        import webview

        start = self._root if self._root.is_dir() else Path.home()
        got = webview.windows[0].create_file_dialog(webview.FOLDER_DIALOG, directory=str(start))
        return self.set_save_root(got[0]) if got else None

    # ---- input ----
    def categories(self) -> list[dict]:
        return [{"n": c.value, "label": LABELS[c]} for c in Category]

    def pick_input(self, folder: bool) -> str | None:
        import webview

        win = webview.windows[0]
        if folder:
            got = win.create_file_dialog(webview.FOLDER_DIALOG)
        else:
            got = win.create_file_dialog(webview.OPEN_DIALOG, file_types=("PDF files (*.pdf)", "All files (*.*)"))
        return got[0] if got else None

    def start(self, path: str) -> dict:
        with self._lock:
            if self._running:
                return {"error": "Still reading the previous scan - wait for it to finish."}
            self._running = True
        try:
            total = check_inputs(list_inputs(Path(path)))
        except Exception as e:  # noqa: BLE001 - any failure is shown to staff, never a silent no-op
            with self._lock:
                self._running = False
            return {"error": str(e) if isinstance(e, InputError) else f"Cannot open {path}: {e}"}
        with self._lock:
            self._reset()
            self._total = total
            self._cancel = False
            self._dirty = True
        threading.Thread(target=self._work, args=(Path(path),), daemon=True).start()
        return {"total": total}

    def _work(self, path: Path) -> None:
        today = self._today()

        def on_page(p: ReadPage) -> None:
            if self._cancel:
                raise _Cancelled
            g = guess_page(p.reading, today)
            with self._lock:
                self._read_pages.append(p)
                self._provisional.append({"index": len(self._provisional), "thumb": _data_url(p.thumb_jpeg),
                                          "category": g.category.value if g.category else None, "check": None,
                                          "group": None, "order": len(self._provisional)})

        try:
            case = read_case(path, self._ocr_factory(), on_page=on_page, today=today)
            review = ReviewState(sort_case(case, today))
            with self._lock:  # the last cancel check and installing the review happen together
                cancelled = self._cancel
                if not cancelled:
                    self._review = review
            if cancelled:
                raise _Cancelled
        except _Cancelled:
            self._drop_cancelled()
        except Exception as e:  # shown on screen; never a silent crash
            with self._lock:
                cancelled = self._cancel
                if not cancelled:
                    self._error = f"{type(e).__name__}: {e}"
                    self._dirty = False  # nothing here can be saved
            if cancelled:
                self._drop_cancelled()
        finally:
            with self._lock:
                self._finished = True
                self._running = False

    def _drop_cancelled(self) -> None:
        with self._lock:
            self._reset()
            self._total = 0
            self._dirty = False

    def cancel(self) -> dict:
        with self._lock:
            if not self._running or self._review is not None:  # nothing reading, or already ready to review
                return {"cancelled": False}
            self._cancel = True
            return {"cancelled": True}

    def has_unsaved(self) -> bool:
        with self._lock:
            return self._dirty

    def clear(self) -> dict:
        """Close the current student (after Save, or after a failed read) so the start screen is empty."""
        with self._lock:
            if self._running:
                return {"cleared": False}
            self._reset()
            self._dirty = False
            return {"cleared": True}

    # ---- review ----
    def state(self, student_name: str | None = None) -> dict:
        with self._lock:
            r = self._review
            if r is None:
                failed = self._finished and self._error is not None
                return {"done": len(self._provisional), "total": self._total, "finished": self._finished,
                        "error": self._error, "warnings": [], "test_line": "", "student_name": "",
                        "pages": list(self._provisional), "files": [], "unsaved": False, "saved_to": None, "failed": failed,
                        "blockers": ["Reading failed - open the scan again" if failed else "Still reading"]}
            name = r.result.student_name if student_name is None else student_name
            return {
                "done": len(r.pages), "total": self._total, "finished": True, "error": self._error,
                "warnings": r.result.warnings, "test_line": r.result.test_line,
                "student_name": r.result.student_name,
                "pages": [{"index": p.index, "thumb": _data_url(p.thumb_jpeg),
                           "category": p.category.value if p.category else None,
                           "check": p.check.value if p.check else None, "group": p.group, "order": p.order,
                           "rotation": p.rotation}
                          for p in r.pages],
                "files": [[c.value, n] for c, n in r.files()],
                "blockers": r.blockers(name),
                "unsaved": self._dirty or (self._saved_to is not None and name.strip() != self._saved_name),
                "saved_to": str(self._saved_to) if self._saved_to else None, "failed": False,
            }

    def page_image(self, index: int) -> str:
        with self._lock:
            src = self._review.pages[index].src if self._review else self._read_pages[index].src
            rotation = self._review.pages[index].rotation if self._review else 0
        if src.from_image:
            img = open_upright(src.source)
            img.thumbnail((int(8.3 * VIEW_DPI), int(11.7 * VIEW_DPI)))
        else:
            pdf = pdfium.PdfDocument(src.source)
            try:
                img = pdf[src.file_page - 1].render(scale=VIEW_DPI / 72).to_pil().convert("RGB")
            finally:
                pdf.close()
        if rotation:
            img = img.rotate(-rotation, expand=True)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=80)
        return _data_url(buf.getvalue())

    def _edit(self, fn: Callable[[ReviewState], object]) -> dict:
        with self._lock:
            if self._review is not None:
                fn(self._review)
                self._dirty = True
        return self.state()

    def set_category(self, index: int, n: int, whole_group: bool) -> dict:
        return self._edit(lambda r: r.set_category(index, Category(n), whole_group))

    def rotate(self, index: int) -> dict:
        return self._edit(lambda r: r.rotate(index))

    def move_within_file(self, index: int, new_pos: int) -> dict:
        return self._edit(lambda r: r.move_within_file(index, new_pos))

    def put_remaining_in_others(self) -> dict:
        return self._edit(lambda r: r.put_remaining_in_others())

    def save(self, student_name: str) -> dict:
        with self._lock:
            r = self._review
            if r is None:
                return {"error": "Still reading"}
            blockers = r.blockers(student_name)
            if blockers:
                return {"error": "; ".join(blockers)}
            pages = list(r.pages)
            # Re-saving replaces this student's earlier copy, unless staff have since picked another folder.
            replace = self._saved_to if self._saved_to and self._saved_to.parent == self._root else None
        try:
            out = write_case(pages, self._root, folder_name(student_name, self._today()), replace=replace)
        except Exception as e:  # noqa: BLE001 - e.g. a source PDF moved away: tell staff, nothing half-saved
            return {"error": f"Could not save: {e}"}
        with self._lock:
            self._dirty = False
            self._saved_to, self._saved_name = out, student_name.strip()
        return {"folder": str(out)}

    def open_folder(self, path: str) -> None:
        os.startfile(path)  # noqa: S606 (Windows only, local folder the app just wrote)
