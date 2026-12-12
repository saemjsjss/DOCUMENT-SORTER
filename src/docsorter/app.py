"""The desktop window: the review page in Edge WebView2, calling Api through js_api. No network."""

from __future__ import annotations

from pathlib import Path

from .api import Api
from .reader import OcrEngine

UI = Path(__file__).parent / "ui" / "index.html"


def run_window(threads: int = 4) -> None:
    import webview

    api = Api(ocr_factory=lambda: OcrEngine(threads=threads))
    webview.create_window("Document Sorter", url=str(UI), js_api=api, width=1366, height=860, min_size=(1100, 700))
    # pywebview serves the local page from its own server bound to 127.0.0.1.
    webview.start(gui="edgechromium", http_server=True)
