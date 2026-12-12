# Vendored from PEERDOC

Source: PEERDOC (`C:\Users\user\Documents\PEERDOC`), commit `a24774e`.

Files copied unchanged:
- `src/hklv_ocr/reading.py` -> `src/hklv_ocr/reading.py`
- `src/hklv_extract/text.py`, `mrz.py`

Copied with one change:
- `src/hklv_extract/classify.py`: `from .common_fields import TRANSLATION_RE` replaced by the same
  regex copied verbatim from `common_fields.py:18`, because `common_fields` needs `hklv_rules`.

Rule changes for Document Sorter go in `src/docsorter/`, not here. PEERDOC itself is never edited
for this project.
