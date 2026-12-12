"""The desktop window: the review page in Edge WebView2, calling Api through js_api. No network."""

from __future__ import annotations

import json
from pathlib import Path

from .api import Api
from .reader import OcrEngine
from .settings import settings_path

UI = Path(__file__).parent / "ui" / "index.html"


def dropped_path(event: dict) -> tuple[str | None, str | None]:
    """(path, None) for one dropped file or folder; (None, message) when several were dropped."""
    files = (event.get("dataTransfer") or {}).get("files") or []
    if len(files) > 1:
        return None, f"Drop one PDF or one folder at a time ({len(files)} files were dropped)."
    path = files[0].get("pywebviewFullPath") if files else None
    return (path or None), None


def run_window(threads: int = 4) -> None:
    import webview

    from webview.dom import DOMEventHandler

    api = Api(ocr_factory=lambda: OcrEngine(threads=threads), settings_file=settings_path())
    window = webview.create_window("Document Sorter", url=str(UI), js_api=api, width=1366, height=860,
                                   min_size=(1100, 700))

    def on_drop(event: dict) -> None:
        path, error = dropped_path(event)
        if path or error:
            window.evaluate_js(f"window.onDropped && window.onDropped({json.dumps(path)}, {json.dumps(error)})")

    def on_loaded() -> None:  # runs on every page load; a reload starts with no listeners
        window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True)
        window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)

    def on_closing() -> bool:
        if api.has_unsaved() and not window.create_confirmation_dialog(
                "Document Sorter", "This student's pages are not saved yet. Leave without saving?"):
            return False  # stay open
        return True

    window.events.loaded += on_loaded
    window.events.closing += on_closing
    # pywebview serves the local page from its own server bound to 127.0.0.1.
    webview.start(gui="edgechromium", http_server=True)
