# Everyday Features (v0.2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a remembered save folder, drag-and-drop, Cancel, a close warning, page rotation and an About box to Document Sorter.

**Architecture:** Behaviour lives in `Api` / `ReviewState` / `writer` (unit-tested); a new `settings.py` holds the
per-PC JSON settings; `app.py` wires the window-only parts (drop, closing) to `Api`; the UI calls the new `Api`
methods through the existing `call()` bridge.

**Tech Stack:** Python 3.12, pywebview 6.2.1 (Edge WebView2), pypdfium2, Pillow, pytest.

**Spec:** `docs/specs/2026-12-12-everyday-features-design.md`

## Global Constraints

- Version string is exactly `0.2.0`.
- Settings file: `%APPDATA%\DocumentSorter\settings.json`, key `save_root`; missing/broken file → defaults.
- Default save folder stays `Documents\Sorted Students` (`writer.default_root()`).
- No new dependencies, no network.
- Tests never write outside `tmp_path`: `Api` persists settings only when given `settings_file`.
- Every Api method stays JSON-safe and listed in `PUBLIC` if the UI calls it.

## Review Focus

1. Settings file corrupt or not JSON → app starts with the default folder (test in Task 2).
2. Chosen save folder unusable at save time (its path runs through a file / drive gone) → Save returns `{"error"}`, nothing half-saved (test in Task 2).
3. Cancel pressed when nothing is reading, or twice → no error, state unchanged (test in Task 3).
4. A PDF page that already carries a /Rotate from the scanner, then turned by staff → rotations add, mod 360 (test in Task 4).
5. Dropping a non-PDF file or several files → first path goes to `start`, which already returns a clear error for bad input (Task 6, manual check).

---

### Task 1: Version and About

**Files:**
- Modify: `src/docsorter/__init__.py`, `pyproject.toml`, `src/docsorter/api.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Produces: `docsorter.__version__: str`; `Api.about() -> dict` → `{"version": "0.2.0"}` (Task 2 adds `save_root`).

- [ ] Step 1: Write `test_about_reports_version`: `assert Api().about()["version"] == "0.2.0" == docsorter.__version__`.
- [ ] Step 2: Run `uv run pytest tests/test_api.py -k about -q` → FAIL (no `about`).
- [ ] Step 3: Add `__version__ = "0.2.0"` to `__init__.py`; in `pyproject.toml` replace `version = "0.1.0"` with `dynamic = ["version"]` and add `[tool.hatch.version] path = "src/docsorter/__init__.py"`; add `Api.about` and `"about"` to `PUBLIC`.
- [ ] Step 4: Run the test → PASS; `uv sync` succeeds.
- [ ] Step 5: Commit `feat: version 0.2.0 and Api.about`.

### Task 2: Remembered save folder

**Files:**
- Create: `src/docsorter/settings.py`
- Modify: `src/docsorter/api.py`
- Test: `tests/test_settings.py`, `tests/test_api.py`

**Interfaces:**
- Produces: `settings.settings_path() -> Path` (`%APPDATA%\DocumentSorter\settings.json`, falling back to `~/AppData/Roaming`);
  `settings.load_settings(path: Path) -> dict` (`{}` when missing/unreadable/not a dict);
  `settings.save_settings(path: Path, data: dict) -> None` (creates parent dir, writes UTF-8 JSON).
- `Api.__init__(..., root: Path | None = None, settings_file: Path | None = None)`: save folder = `root` if given,
  else `load_settings(settings_file).get("save_root")` if set, else `default_root()`.
- `Api.save_root() -> str`; `Api.set_save_root(path: str) -> dict` → `{"save_root": str}` or `{"error": str}`
  (error when `path` is empty or exists and is not a folder); persists when `settings_file` is set.
- `Api.pick_save_root() -> dict | None`: folder dialog starting at the current folder, then `set_save_root`; `None` if cancelled.
- `about()` gains `"save_root"`. All three new names go in `PUBLIC`.

- [ ] Step 1: Tests in `tests/test_settings.py`: `test_roundtrip` (save then load returns same dict);
  `test_missing_file_is_empty`; `test_broken_json_is_empty` (file contents `"{not json"` → `{}`);
  `test_non_dict_json_is_empty` (`[1,2]` → `{}`).
- [ ] Step 2: Tests in `tests/test_api.py`: `test_save_root_defaults_to_documents` (`Api().save_root() == str(default_root())` with no settings file);
  `test_set_save_root_persists_and_is_used` (Api with `settings_file=tmp/s.json`, `set_save_root(tmp/"shared")`, a new Api with the same file
  reports that folder, and after reading + OTHERS + `save("RINA KHAN")` the folder is under `tmp/"shared"`);
  `test_set_save_root_rejects_a_file` (path of an existing file → `"error" in result`, folder unchanged);
  `test_save_to_unusable_folder_returns_error` (settings point to `tmp/"afile"/"sub"` where `afile` is a file → `save` returns `{"error"}`, no `.partial` folders left).
- [ ] Step 3: Run `uv run pytest tests/test_settings.py tests/test_api.py -q` → new tests FAIL.
- [ ] Step 4: Implement `settings.py` and the Api changes (`save()` writes to the current save folder).
- [ ] Step 5: Run the full suite → PASS.
- [ ] Step 6: Commit `feat: choose and remember the save folder`.

### Task 3: Cancel and unsaved tracking

**Files:**
- Modify: `src/docsorter/api.py`
- Test: `tests/test_api.py`

**Interfaces:**
- `Api.cancel() -> dict` → `{"cancelled": bool}`: sets a flag checked in `_work`'s `on_page`; reading stops after the
  current page, then `_reset()` runs and `_total` becomes 0 (UI returns to start). Idle → `{"cancelled": False}`, no change.
- `Api.has_unsaved() -> bool`: True from a successful `start` until `save` succeeds or a cancel completes.
- Both in `PUBLIC`.

- [ ] Step 1: Tests: `test_cancel_stops_reading` (an OCR that blocks on a `threading.Event` after its first call; 3-page PDF;
  wait for `done == 1`, `cancel()` → `{"cancelled": True}`, release the event, wait until a new `start` is accepted;
  before that, `state()["total"] == 0` and `pages == []`); `test_cancel_when_idle_is_harmless` (twice, both `{"cancelled": False}`);
  `test_has_unsaved_lifecycle` (False before start, True after start and after finish, False after a successful save).
- [ ] Step 2: Run → FAIL.
- [ ] Step 3: Implement with a private `_Cancelled(Exception)` raised from `on_page`; `_work` catches it and resets; `_saved` flag for `has_unsaved`.
- [ ] Step 4: Full suite → PASS.
- [ ] Step 5: Commit `feat: cancel reading; track unsaved work`.

### Task 4: Rotate pages

**Files:**
- Modify: `src/docsorter/sorter.py` (`PageResult.rotation: int = 0`, last field), `src/docsorter/review.py`,
  `src/docsorter/writer.py`, `src/docsorter/api.py`
- Test: `tests/test_review.py`, `tests/test_writer.py`, `tests/test_api.py`

**Interfaces:**
- `ReviewState.rotate(index: int) -> None`: `rotation = (rotation + 90) % 360` clockwise, and replaces `thumb_jpeg`
  with the thumbnail turned 90° clockwise (skip the image step when `thumb_jpeg` is empty).
- `write_case` honours `rotation`: PDF page → `page.set_rotation((page.get_rotation() + rotation) % 360)` on the imported page;
  image page and the PHOTO JPG → picture turned clockwise by `rotation` before saving.
- `Api.rotate(index: int) -> dict` (returns `state()`); `state()` pages include `"rotation"`; `page_image` renders turned. In `PUBLIC`.

- [ ] Step 1: Tests: `test_rotate_cycles` (4 calls → 0, 1 call → 90) in test_review;
  `test_rotated_pdf_page_saved_turned` (portrait one-page PDF, rotation 90 → saved page renders wider than tall);
  `test_rotation_adds_to_existing_page_rotate` (source page already `/Rotate 90`, rotation 90 → saved `get_rotation() == 180`);
  `test_rotated_image_page_saved_turned` (portrait PNG, rotation 270 → saved page wider than tall);
  `test_api_rotate_changes_thumb_and_view` (after `rotate(0)`, state page 0 has `rotation == 90`, thumb differs, `page_image(0)` decodes wider than tall).
- [ ] Step 2: Run → FAIL.
- [ ] Step 3: Implement.
- [ ] Step 4: Full suite → PASS.
- [ ] Step 5: Commit `feat: rotate pages`.

### Task 5: Screen controls and window wiring

**Files:**
- Modify: `src/docsorter/ui/index.html`, `src/docsorter/ui/app.js`, `src/docsorter/ui/style.css`, `src/docsorter/app.py`

**Interfaces:**
- Consumes: `about`, `save_root`, `pick_save_root`, `cancel`, `has_unsaved`, `rotate` from Tasks 1–4.
- UI adds: header **About** button (alert "Document Sorter <version> — works offline. Saves to: <folder>");
  side panel "Save to: <folder>" line + **Change…** button above Save; **Cancel** button in the header shown only while reading
  (after `cancel`, poll until `total == 0`, then show the start screen); **Rotate ⟳** button at the start of the category picker and the
  **R** key; `window.onDropped(path)` → `open(path)`; start screen text "…or drag a PDF or folder onto this window".
- `app.py`: `Api(..., settings_file=settings_path())`; on `window.events.loaded`, register
  `window.dom.document.events.dragover` (prevent default) and `.drop` via `DOMEventHandler(on_drop, True, True)`; `on_drop`
  takes `event["dataTransfer"]["files"][0]["pywebviewFullPath"]` and calls `window.evaluate_js(f"window.onDropped({json.dumps(path)})")`;
  `window.events.closing += on_closing` returning `False` when `api.has_unsaved()` and
  `window.create_confirmation_dialog("Document Sorter", "This student's pages are not saved yet. Leave without saving?")` is False.

- [ ] Step 1: Implement the UI and `app.py` changes.
- [ ] Step 2: Full suite → PASS (unchanged count + earlier tasks).
- [ ] Step 3: Browser check via `uv run python -m docsorter` dev bridge (or `devserver.serve`) at 1366×768: About shows 0.2.0; Change… is
  present; open the sample, Cancel mid-read returns to start; reopen, R turns page 1 and the big view; Save lands in the chosen folder
  (use a scratch folder via `set_save_root`, delete it after).
- [ ] Step 4: Commit `feat: save-to, cancel, rotate, about and drop on the screen; close warning`.

### Task 6: Package and release notes

**Files:**
- Modify: `docs/RELEASE-NOTES.md`

- [ ] Step 1: Add a v0.2.0 section listing the six features and the Unblock-File step for copied folders.
- [ ] Step 2: Run `packaging/build.ps1` → `dist\DocumentSorter\DocumentSorter.exe` and the portable zip rebuilt.
- [ ] Step 3: Start the packaged exe; confirm the window opens, About shows 0.2.0, and closing with nothing open asks nothing.
- [ ] Step 4: Commit `docs: v0.2.0 release notes`.
