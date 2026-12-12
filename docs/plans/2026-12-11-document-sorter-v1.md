# Document Sorter v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An offline Windows desktop app that takes one student's combined scan (or a folder of PDFs/photos), guesses a category for every page, lets staff fix the guesses on one review screen, and saves a folder of fixed-numbered category PDFs.

**Architecture:** A Python package `docsorter`. Reading runs in the background: pypdfium2 renders pages, RapidOCR (PP-OCRv4 mobile ONNX, CPU) reads them, and zxing-cpp reads barcodes. The rules run on the text: vendored PEERDOC `classify_page`, then the spike's spaceless, office, owner and scan-order rules, each in a focused module. A `ReviewState` object holds the staff edits; `writer` saves them. The window is pywebview (WebView2) showing a local HTML page that calls Python through pywebview's `js_api`. A dev-only HTTP bridge on 127.0.0.1 lets the same page run in a browser for testing.

**Tech Stack:** Python 3.12 (uv), rapidocr-onnxruntime 1.4.4, onnxruntime, pypdfium2, zxing-cpp, Pillow, numpy, pydantic 2 (needed by the vendored modules), pywebview 5, pytest, PyInstaller, Inno Setup 6.

**Spec:** `C:\ALL AI\DOCUMENT SORTER\docs\specs\2026-12-11-document-sorter-design.md` (approved 2026-12-11). Throwaway spike, the reference for every rule: `C:\ALL AI\DOCUMENT SORTER\spike-cpu-ocr\sort_test.py` and `language_tests.py`.

## Global Constraints

- **Repo:** `C:\ALL AI\DOCUMENT SORTER` becomes a local git repo (`git init`). The user will give a GitHub repo later. Never push until the user says so.
- **Never commit student data.** `.gitignore` must list `samples/`, `results/`, `spike-cpu-ocr/`, `*.pkl`, `build/` and `dist/`. Unit tests use synthetic text pages only.
- **No network calls at all.** No telemetry and no update check. The only socket allowed is the dev bridge, bound to `127.0.0.1`.
- **Never edit PEERDOC.** Vendor these files from PEERDOC commit `a24774e`: `src/hklv_ocr/reading.py`, `src/hklv_extract/classify.py`, `text.py` and `mrz.py`.
- **Defaults:** 150 dpi, 4 OCR threads (adjustable), and English text only.
- **Category numbers, labels and file names** are exactly the table in Task 1. They never depend on which files are present. File name: `<n> <LABEL UPPER>.pdf`. The Photo is also saved as `2 PHOTO.jpg`.
- **Every input page ends up in exactly one output file.** Save is refused while any page has no category (CHECK). CHECK files are written only by the eval tool (`allow_check=True`).
- **The sorter itself never chooses OTHERS.** Only a staff action puts a page there.
- **Order inside a file:** pages keep scan order, except that in a NID/death group the translation pages (30 or more lines) come before the original. Staff can drag pages to reorder within a file.
- **Output:** `<Documents>\Sorted Students\<STUDENT NAME> <YYYY-MM-DD>`. The app never overwrites an existing folder: it adds ` (2)`, ` (3)` and so on.
- **Targets:** at most 2 min for 30 pages on an office Core i3/i5. At least 80% right before review, and never below the spike: 186/197 on the 7 split folders and 76/76 on the two merged scans. Installer under about 300 MB, RAM under about 1.5 GB, per-user install with no admin rights.

## Review Focus

1. **A broken input**: an encrypted, corrupt or empty PDF, an empty folder, or an image Pillow cannot open. Expect a clear message naming the file, raised before any reading starts, with no crash and no half-written output. The test goes in Task 2.
2. **A save that fails or races**: the folder already exists, or the disk is full or read-only partway through. Expect nothing overwritten and no half-filled student folder left behind; files are written to a `.partial` folder and renamed at the end. The tests go in Task 6.
3. **No name read**: there is no passport MRZ, or the name has characters Windows forbids. Expect the folder name to be cleaned, and Save to ask staff to type the name. Never save with an empty name. The tests go in Tasks 6 and 9.
4. **A long scan** (100+ pages, phone photos of 12 MP or more). Expect memory to stay flat: full-size page images are dropped after OCR, and only small thumbnails are kept. Photos are scaled to page size. The test goes in Task 2.
5. **A sideways, blank or unreadable page**. Expect it to land in CHECK as "not sorted", never crash, and never be silently given to a neighbour's category unless a continuation rule says so. The test goes in Task 5.

---

## File structure

```
C:\ALL AI\DOCUMENT SORTER\
  pyproject.toml            uv project; deps above; [project.scripts] docsorter = "docsorter.__main__:main"
  .gitignore
  CONTEXT.md                (modify) categories updated to the spec, section 4
  src\hklv_ocr\reading.py   vendored, unchanged
  src\hklv_extract\{__init__,classify,text,mrz}.py   vendored; classify's one import of common_fields replaced
  src\hklv_extract\VENDORED.md   source commit, files, the one change
  src\docsorter\
    categories.py   Category enum, labels, file stems, CheckReason
    reader.py       inputs -> PageReading + thumbnails (render, OCR, barcodes, page-1 MRZ shortcut)
    patterns.py     squash(), has(), every pattern tuple from the spike
    language_tests.py   port of spike language_tests.py
    page_rules.py   one page -> PageGuess (classify, affidavit, language test, spaceless, office rules)
    owners.py       reference names, NID/death grouping, owners, same_person()
    sequence.py     continuation rules between neighbouring pages
    sorter.py       ReadCase -> SortResult (runs the above in the spike's order)
    writer.py       folder naming, saving PDFs + photo JPG
    review.py       ReviewState: staff edits, blockers, summary
    api.py          Api class exposed to the page; background reading worker
    devserver.py    dev-only HTTP bridge to Api on 127.0.0.1
    app.py          pywebview window
    __main__.py     CLI: `docsorter` (window), `docsorter sort IN --out DIR` (headless), `docsorter bench IN`
    ui\index.html, ui\app.js, ui\style.css
  tools\eval_samples.py   accuracy + speed on samples\ (prints the spike's summary)
  tools\make_expected.py  spike CSV -> samples\expected\<case>.csv
  packaging\docsorter.spec, packaging\installer.iss, packaging\build.ps1
  tests\helpers.py, tests\test_*.py
```

---

### Task 1: Repo, vendored PEERDOC rules, categories

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/hklv_ocr/__init__.py`, `src/hklv_ocr/reading.py`, `src/hklv_extract/__init__.py` (empty), `classify.py`, `text.py`, `mrz.py`, `VENDORED.md`, `src/docsorter/__init__.py`, `src/docsorter/categories.py`, `tests/helpers.py`
- Modify: `CONTEXT.md`
- Test: `tests/test_vendored.py`, `tests/test_categories.py`

**Interfaces:**
- Produces:
  - `Category(IntEnum)`: `PASSPORT=1, PHOTO=2, BIRTH_CERTIFICATE=3, STUDENT_NID=4, FAMILY_CERT=5, FATHER_NID=6, MOTHER_NID=7, FATHER_DEATH_CERT=8, MOTHER_DEATH_CERT=9, ACADEMIC_CERT=10, BANK_STATEMENT=11, TRADE_LICENCE=12, IELTS_TOPIK=13, AFFIDAVIT=14, ID_CARD_CV=15, INCOME_TAX=16, STATEMENT_STUDY_PLAN=17, ECA=18, RECOMMENDATION_LETTER=19, OTHERS=20`.
  - `LABELS: dict[Category, str]`, with labels: "Passport", "Photo", "Birth Certificate", "Student NID", "Family Cert", "Father NID", "Mother NID", "Father Death Cert", "Mother Death Cert", "Academic Cert", "Bank Statement", "Trade Licence", "IELTS-TOPIK", "Affidavit", "ID Card-CV", "Income Tax", "Personal Statement-Study Plan", "ECA", "Recommendation Letter", "Others". These match the spike's names, so spike CSVs map 1:1.
  - `file_stem(c: Category) -> str` and `from_label(label: str) -> Category`.
  - `CheckReason(str, Enum)`: `NOT_SORTED="not sorted"`, `OWNER_UNKNOWN="owner unknown"`. `CHECK_FILE = {NOT_SORTED: "CHECK - NOT SORTED", OWNER_UNKNOWN: "CHECK - NID OWNER UNKNOWN"}`.
  - `tests/helpers.py`: `page(*lines: str, n: int = 1, barcodes: tuple[str, ...] = (), picture: bool = False) -> PageReading`. This builds a synthetic page: one line per string, stacked 40 px apart, and `picture=True` adds an `image` LayoutBlock. Also `case_of(*pages: PageReading, page1_is_passport: bool = True) -> ReadCase` (Task 2 types; add it in Task 2), which wraps synthetic pages with dummy sources and empty thumbnails.

- [ ] **Step 1:** Run `git init` in `C:\ALL AI\DOCUMENT SORTER` and write the `.gitignore` from Global Constraints. Run `uv init --package --python 3.12` (or write `pyproject.toml` by hand with a src layout and packages `docsorter`, `hklv_ocr`, `hklv_extract`). Then `uv add rapidocr-onnxruntime==1.4.4 pypdfium2 zxing-cpp pillow numpy "pydantic>=2" pywebview` and `uv add --dev pytest pyinstaller`.
- [ ] **Step 2:** Copy the 4 PEERDOC files listed in Global Constraints. In `classify.py`, replace `from .common_fields import TRANSLATION_RE` with the regex copied verbatim from PEERDOC `common_fields.py:18`. Write `VENDORED.md` saying where the files came from (commit `a24774e`) and what that one change was.
- [ ] **Step 3: Write the failing tests**

```python
# tests/test_categories.py
def test_fixed_numbers_and_stems():
    assert file_stem(Category.FATHER_NID) == "6 FATHER NID"
    assert file_stem(Category.ID_CARD_CV) == "15 ID CARD-CV"
    assert file_stem(Category.STATEMENT_STUDY_PLAN) == "17 PERSONAL STATEMENT-STUDY PLAN"
    assert file_stem(Category.OTHERS) == "20 OTHERS"
    assert len(Category) == 20 and from_label("Trade Licence") is Category.TRADE_LICENCE

# tests/test_vendored.py
MRZ = ("P<BGDKHAN<<RINA<<<<<<<<<<<<<<<<<<<<<<<<<<", "A123456784BGD0001014F3001014<<<<<<<<<<<<<<04")
def test_vendored_classify_reads_passport():
    c = classify_page(page("PEOPLE'S REPUBLIC OF BANGLADESH", "PASSPORT", *MRZ), date(2026, 12, 11))
    assert c.kind is PageKind.PASSPORT
def test_blank_page_is_ignored():
    assert classify_page(page(), date(2026, 12, 11)).kind is PageKind.IGNORED
```
(If the vendored MRZ checksum logic rejects that sample MRZ, build a valid one with check digits computed in the test. The point is that a passport is recognised offline with no PEERDOC on `sys.path`.)

- [ ] **Step 4:** Run `uv run pytest tests/test_categories.py tests/test_vendored.py -v`. Expected: FAIL, because `categories` doesn't exist yet.
- [ ] **Step 5:** Implement `categories.py` and `tests/helpers.py` per the Interfaces block.
- [ ] **Step 6:** Run `uv run pytest -v`. Expected: all PASS. Also run `python -c "import sys; assert not any('PEERDOC' in p for p in sys.path)"` inside `uv run`.
- [ ] **Step 7:** Update `CONTEXT.md`: replace its category list and "Standard order" with the 20 categories of Task 1. Add one line each for the OTHERS rule and the employment rule (spec 6.2 / 6.4).
- [ ] **Step 8:** Commit: `git add -A && git commit -m "chore: scaffold Document Sorter with vendored PEERDOC rules and fixed categories"`, ending with the Co-Authored-By line. First run `git status` and check that `samples/` and `spike-cpu-ocr/` are not staged.

---

### Task 2: Reader (inputs → PageReading + thumbnails)

**Files:**
- Create: `src/docsorter/reader.py`
- Test: `tests/test_reader.py`

**Interfaces:**
- Consumes: `PageReading`, `TextLine`, `LayoutBlock` and `Barcode` (vendored), plus `classify_page` and `PageKind`.
- Produces:
  - `class InputError(Exception)`: the message names the bad file.
  - `@dataclass(frozen=True) class PageSource: source: Path; file_page: int; from_image: bool`
  - `@dataclass class ReadPage: reading: PageReading; src: PageSource; thumb_jpeg: bytes; seconds: float`
  - `@dataclass class ReadCase: pages: list[ReadPage]; page1_is_passport: bool`
  - `list_inputs(path: Path) -> list[Path]`: a PDF gives `[path]`. A folder gives its PDFs and images (`.jpg .jpeg .png .bmp .tif .tiff .webp`), with the passport file first (stem contains PASSPORT and not PHOTO/PICTURE), then by name.
  - `check_inputs(files: list[Path]) -> int`: opens every file and returns the total page count. Raises `InputError` for an encrypted, corrupt or 0-page PDF, an unreadable image, or no files.
  - `OcrFn = Callable[[np.ndarray, int], list[TextLine]]`, called as `(rgb, y_offset)`.
  - `class OcrEngine: __init__(self, threads: int = 4)`, plus `__call__(self, rgb, y_offset=0) -> list[TextLine]` (RapidOCR with `intra_op_num_threads=threads, inter_op_num_threads=1`; BGR input as in the spike's `ocr_lines`).
  - `read_case(path: Path, ocr: OcrFn, dpi: int = 150, on_page: Callable[[ReadPage], None] | None = None, today: date | None = None) -> ReadCase`

- [ ] **Step 1: Write the failing tests.** Use a fake `ocr` that returns lines from a dict keyed by page number, so no model runs. Generate PDFs with Pillow (`Image.save(..., "PDF", save_all=True)`).

```python
def test_folder_order_passport_first(tmp_path): # files "b.pdf", "a.jpg", "1 PASSPORT.pdf", "2 PHOTO PASSPORT.jpg"
    assert [f.name for f in list_inputs(tmp_path)] == ["1 PASSPORT.pdf", "2 PHOTO PASSPORT.jpg", "a.jpg", "b.pdf"]
def test_corrupt_pdf_raises_input_error(tmp_path):   # b"not a pdf" written as x.pdf
    with pytest.raises(InputError, match="x.pdf"): check_inputs([tmp_path / "x.pdf"])
def test_empty_folder_raises(tmp_path):
    with pytest.raises(InputError): check_inputs(list_inputs(tmp_path))
def test_page1_reads_bottom_strip_only_when_passport(tmp_path):
    # fake ocr records (rgb_height, y_offset) per call; page 1 strip returns MRZ lines. A4 at 150 dpi renders 1754 px tall.
    case = read_case(two_page_pdf, fake_ocr, today=TODAY)
    assert case.page1_is_passport and fake_ocr.calls[0][1] == int(1754 * 0.6)
    assert len(fake_ocr.calls) == 2   # strip of page 1 + full page 2; page 1 not read twice
def test_page1_not_passport_reads_full_page_and_flags(tmp_path):
    case = read_case(pdf_without_mrz, fake_ocr, today=TODAY)
    assert not case.page1_is_passport and len(fake_ocr.calls) == 1 + n_pages
def test_big_photo_scaled_and_thumbnail_small(tmp_path):  # 4000x3000 JPG
    case = read_case(tmp_path, fake_ocr, today=TODAY)
    r = case.pages[0]
    assert max(r.reading.width, r.reading.height) <= int(11.7 * 150) and len(r.thumb_jpeg) < 40_000
def test_on_page_called_in_order(tmp_path):
    seen = []; read_case(three_page_pdf, fake_ocr, on_page=lambda p: seen.append(p.reading.page_no), today=TODAY)
    assert seen == [1, 2, 3]
```

- [ ] **Step 2:** Run `uv run pytest tests/test_reader.py -v`. Expected: FAIL (import error).
- [ ] **Step 3: Implement `reader.py`**, porting the spike's `iter_pages`, `ocr_lines`, `read_barcodes` and `make_reading`, and the page-1 logic in `run()`. Details:
  - Page 1: OCR only `rgb[int(h*0.6):]`. If `classify_page` says PASSPORT, stop there; otherwise read the full page.
  - Photo candidate: fewer than 3 lines and `rgb.std() > 25` gives an `image` block.
  - Thumbnail: 160 px wide, JPEG quality 70.
  - Memory: drop the full-size `rgb` after each page (Review Focus 4). Keep nothing but the `ReadPage`.
  - `read_case` calls `check_inputs` first.
- [ ] **Step 4:** Run `uv run pytest tests/test_reader.py -v`. Expected: PASS.
- [ ] **Step 5:** Integration check on real OCR: `uv run python -c "from docsorter.reader import *; from pathlib import Path; c=read_case(Path(r'C:\ALL AI\DOCUMENT SORTER\samples\Merged_Application_Documents.pdf'), OcrEngine()); print(len(c.pages), c.page1_is_passport, sum(p.seconds for p in c.pages)/len(c.pages))"`. Expected: `31 True` and about 2 s a page on this PC.
- [ ] **Step 6:** Commit: `feat: reader renders, OCRs and thumbnails input pages`.

---

### Task 3: Per-page rules (language tests, spaceless, office rules)

**Files:**
- Create: `src/docsorter/patterns.py`, `src/docsorter/language_tests.py`, `src/docsorter/page_rules.py`
- Test: `tests/test_language_tests.py`, `tests/test_page_rules.py`

**Interfaces:**
- Consumes: `classify_page`, `PageKind`, `Category`, and `owners.same_person` (defined in Task 4). Define a local stub signature until then. Better: implement Task 4's `same_person` in `owners.py` within this task, as its first function.
- Produces:
  - `patterns.py`: `squash(page: PageReading) -> str`, `has(t: str, *rx: str) -> bool`, and the tuples `ACADEMIC_ISSUER, ACADEMIC_PROOF, BANK_PROOF, BANK_SOLVENT, PERSONAL_WRITING, CV, STATEMENT, RECOMMEND, ECA, MAJOR_EXAM, EXAM_CERT, CERTIFY_HEAD`, copied verbatim from `sort_test.py:184-228`, plus `loose_cv(t) -> bool`.
  - `language_tests.py`: the spike file ported as-is: `detect(text: str) -> TestResult | None`, where `TestResult(test: str, markers: tuple[str, ...], score: str)`.
  - `page_rules.py`: `@dataclass(frozen=True) class PageGuess: kind: PageKind; category: Category | None; test: TestResult | None`. `category=None` means not sorted; for a NID/death page it means "owners decide".
  - `KIND_TO_CATEGORY: dict[PageKind, Category | None]`: as in `sort_test.py:68-87`, with "Others" mapped to `None`, FRC to FAMILY_CERT, TIN, employment and trade licence to TRADE_LICENCE, and E_APOSTILLE to ACADEMIC_CERT.
  - `guess_page(reading: PageReading, today: date, student_name: str = "") -> PageGuess`

Rule order inside `guess_page` (the spike's order, now on one page):
1. `classify_page`. An OWNED kind (NID/DEATH) whose squashed text has `AFFIDAVIT` becomes AFFIDAVIT.
2. `detect(text)`: a result gives IELTS_TOPIK with `test` set. This takes priority over OWNED.
3. OWNED gives `category=None`, and returns.
4. Otherwise map with `KIND_TO_CATEGORY`. Then apply the spaceless rules (`sort_test.py:194-207`) and the office rules (`sort_test.py:247-267`), in order. Both only touch a page that is unsorted or ACADEMIC_CERT.
5. **Employment owner (spec 6.2):** applies when the result is an employment certificate: either kind EMPLOYMENT_CERTIFICATE, or the office rule's "to whom it may concern + working words". Find the employee name with `find_labeled(page, ["Name"])` or the regex `CERTIFY\s+THAT\s+(?:MR|MRS|MS|MISS)?\.?\s*([A-Z][A-Z .]+?)(?:,|\s+(?:SON|DAUGHTER|S/O|D/O|IS|HAS|WAS)\b)`. If `same_person(name, student_name)`, the category is ID_CARD_CV; otherwise TRADE_LICENCE.

- [ ] **Step 1: Write the failing tests**, one synthetic page per rule:

```python
D = date(2026, 12, 11)
def cat(*lines, student=""): return guess_page(page(*lines), D, student).category
def test_cv_quoting_ielts_is_not_a_test(): assert cat("CURRICULUM VITAE", "IELTS 6.5", "Email: a@gmail.com") is Category.ID_CARD_CV
def test_ielts_report_is_language_test():
    g = guess_page(page("IELTS", "Test Report Form", "Candidate Number 123", "Overall Band Score 6.5", "British Council"), D)
    assert g.category is Category.IELTS_TOPIK and g.test.test == "IELTS"
def test_board_certificate_garbled_is_academic():
    assert cat("BOARDOFINTERMEDIATEANDSECONDARYEDUCATION", "3ntermediate", "This is to certify that", "Roll No 123") is Category.ACADEMIC_CERT
def test_statement_mentioning_hsc_is_statement(): assert cat("STATEMENT OF PURPOSE", "I passed HSC from Dhaka Board") is Category.STATEMENT_STUDY_PLAN
def test_participation_certificate_is_eca(): assert cat("CERTIFICATE OF PARTICIPATION", "This is to certify that", "Debate Competition") is Category.ECA
def test_academic_without_major_exam_is_eca(): ...   # kind ACADEMIC_CERTIFICATE text with only "Workshop" -> ECA
def test_bank_solvency_spaceless(): assert cat("SONALIBANKPLC", "ACCOUNTNO 123", "BALANCEASON 01/12/2026") is Category.BANK_STATEMENT
def test_affidavit_about_nid_is_affidavit(): ...      # NID-looking page + "AFFIDAVIT" -> Category.AFFIDAVIT
def test_nid_left_to_owners(): ...                    # NID translation page -> category None, kind NID
def test_sponsor_employment_goes_to_trade_licence():
    assert cat("TO WHOM IT MAY CONCERN", "This is to certify that Mr. KARIM UDDIN, son of", "is working as Manager since 2010", student="RINAKHAN") is Category.TRADE_LICENCE
def test_student_employment_goes_to_id_card_cv():
    assert cat("TO WHOM IT MAY CONCERN", "This is to certify that Ms. RINA KHAN, daughter of", "is working as Officer since 2024", student="RINAKHAN") is Category.ID_CARD_CV
def test_blank_is_not_sorted(): assert cat() is None
```
Port the spike's own language-test checks into `test_language_tests.py`: IELTS, TOEFL, PTE, TOPIK, CEFR/EnglishScore, and a CV that only quotes a score (expect None).

- [ ] **Step 2:** Run `uv run pytest tests/test_page_rules.py tests/test_language_tests.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `patterns.py`, `language_tests.py` and `page_rules.py`, plus `owners.same_person(name: str, ref: str) -> bool`. `same_person` is true when `norm_name` distance / max length ≤ 0.34, trying both token orders. `norm_name` is the spike's `norm` (letters only, no MD/MOHAMMAD).
- [ ] **Step 4:** Run the tests again. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: per-page sorting rules from the spike`.

---

### Task 4: NID / death certificate grouping and owners

**Files:**
- Modify: `src/docsorter/owners.py`
- Test: `tests/test_owners.py`

**Interfaces:**
- Consumes: `PageGuess`, `find_labeled`, `levenshtein`, and `PageClass.mrz` from the vendored modules.
- Produces:
  - `Owner = Literal["student", "father", "mother", "unknown"]`
  - `reference_names(readings: list[PageReading], classes: list[PageClass]) -> dict[str, str]`: student comes from the passport MRZ (given names + surname), else from the birth certificate "Name". Father and mother come from the birth certificate. All values are `norm_name`'d.
  - `display_name(classes: list[PageClass]) -> str`: the MRZ "GIVEN SURNAME" in capitals, as printed, or `""`.
  - `@dataclass class NidGroup: pages: list[int]; owner: Owner; death: bool`
  - `group_and_assign(readings: list[PageReading], guesses: list[PageGuess], refs: dict[str, str]) -> tuple[list[NidGroup], list[str]]`. It returns the groups and the warnings, and fills `refs["father"]` and `refs["mother"]` from the student's NID translation when they are missing.
  - `group_category(g: NidGroup) -> Category | None`: student gives STUDENT_NID. Father/mother give their NID, or their DEATH_CERT when `death`. Unknown gives None.

Algorithm (from `sort_test.py:398-450`, kept exactly):
- **Groups:** a page with an OWNED kind and no `test` starts a group. If it has 30 or more lines, and the next page has fewer than 30 lines and an OWNED or IGNORED kind, the next page joins.
- **Owner:** the "Name" label (not Father's/Mother's) matched against the refs, with distance at most 0.34.
- **Merging:** adjacent groups with the same known owner, whose pages touch, merge into one.
- **One pool:** NIDs and death certificates together. If exactly one group is unknown and exactly one person is missing, it goes to that person. A death certificate never goes to the student.
- **Warnings:** more than 3 groups gives `"{n} NID/death documents found - check owners"`. Two groups with the same known owner gives `"Two documents claim the {who} - check owners"`.

- [ ] **Step 1: Write the failing tests** with synthetic pages: a translation with 30+ lines including `Name: RINA KHAN`, `Father: KARIM UDDIN`, `Mother: RAHIMA BEGUM`, and an original with 5 lines.

```python
def test_translation_then_original_is_one_group(): assert groups[0].pages == [0, 1] and groups[0].owner == "student"
def test_original_before_translation_merges(): ...    # [orig(5 lines, owner by name), trans(30+)] same owner -> one group [0,1]
def test_parents_learned_from_student_nid(): ...       # no birth cert; father NID later in scan gets "father"
def test_last_unknown_goes_to_missing_person(): ...    # student + father known, third unreadable name -> "mother"
def test_death_cert_never_student(): ...               # only student missing + unknown death cert -> stays "unknown"
def test_parent_with_nid_and_death_cert(): ...         # father NID + father death cert by name -> both "father"; death -> FATHER_DEATH_CERT
def test_four_documents_warns(): assert any("4 NID/death documents" in w for w in warnings)
def test_two_claim_same_person_warns(): ...
```

- [ ] **Step 2:** Run `uv run pytest tests/test_owners.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement per the Interfaces block and the algorithm above.
- [ ] **Step 4:** Run `uv run pytest -v`. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: NID and death certificate grouping and owners`.

---

### Task 5: Continuations and `sort_case`

**Files:**
- Create: `src/docsorter/sequence.py`, `src/docsorter/sorter.py`
- Test: `tests/test_sequence.py`, `tests/test_sorter.py`

**Interfaces:**
- Consumes: `ReadCase` and `ReadPage` (Task 2), `guess_page` (Task 3), `reference_names`, `display_name`, `group_and_assign` and `group_category` (Task 4).
- Produces:
  - `apply_continuations(readings: list[PageReading], kinds: list[PageKind], cats: list[Category | None]) -> list[Category | None]`. The four passes of `sort_test.py:270-288`, in the same order:
    1. Trade licence absorbs the next unsorted page, unless the previous page is a TIN.
    2. Bank and IELTS absorb the next page when it has their words.
    3. A statement's last page that looks like a CV stays with the statement.
    4. A SOFT category absorbs the next IGNORED page with no `CERTIF`. SOFT = {ID_CARD_CV, STATEMENT_STUDY_PLAN, RECOMMENDATION_LETTER, ECA}.
  - `@dataclass class PageResult: index: int; src: PageSource; thumb_jpeg: bytes; lines: int; category: Category | None; check: CheckReason | None; group: int | None; order: int`
  - `@dataclass class SortResult: pages: list[PageResult]; warnings: list[str]; test_line: str; student_name: str`
  - `sort_case(case: ReadCase, today: date) -> SortResult`

`sort_case` steps:
1. Classify every page, then get `refs` and `display_name`.
2. `guess_page(..., student_name=refs["student"])` for each page.
3. `group_and_assign`. Group pages take `group_category`; an unknown owner gives `check=OWNER_UNKNOWN`.
4. `apply_continuations`. Any page still None gets `check=NOT_SORTED`.
5. Set `order`: the scan index, except that inside each group, pages with 30 or more lines go first (a stable sort).
6. `warnings`: `"Page 1 is not a passport - check the scan order"` when `not case.page1_is_passport`, then the owner warnings, then `"{n} pages not sorted"` when n > 0.
7. `test_line`: `f"{test}, overall {score}"` from the first page with a test (just `test` when the score is empty), or `""`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_trade_licence_absorbs_unreadable_original(): assert out == [TL, TL]
def test_tin_does_not_absorb(): ...     # [TIN(kind TIN_CERTIFICATE, cat TL), None] -> [TL, None]
def test_bank_absorbs_transaction_page(): ...
def test_soft_does_not_absorb_certificate(): ...   # [ECA, IGNORED page with "CERTIFICATE"] -> [ECA, None]
def test_sideways_or_blank_page_is_check_not_sorted():   # Review Focus 5
    r = sort_case(case_of(page("PASSPORT", *MRZ), page()), D)
    assert r.pages[1].category is None and r.pages[1].check is CheckReason.NOT_SORTED and "1 pages not sorted" in r.warnings
def test_translation_ordered_before_original(): ...  # scan [orig, trans] same owner -> orders put trans first
def test_page1_warning(): ...
def test_test_line(): assert r.test_line == "IELTS, overall 6.5"
def test_every_page_has_exactly_one_result(): assert [p.index for p in r.pages] == list(range(len(case.pages)))
```

- [ ] **Step 2:** Run `uv run pytest tests/test_sequence.py tests/test_sorter.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `uv run pytest -v`. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: continuation rules and sort_case pipeline`.

---

### Task 6: Writer (folder naming, PDFs, photo JPG, safe save)

**Files:**
- Create: `src/docsorter/writer.py`
- Test: `tests/test_writer.py`

**Interfaces:**
- Consumes: `PageResult`, `Category`, `file_stem`, `CHECK_FILE`.
- Produces:
  - `default_root() -> Path`: `Path.home() / "Documents" / "Sorted Students"`.
  - `folder_name(student: str, today: date) -> str`: strips `<>:"/\|?*` and control characters, collapses spaces, trims trailing dots and spaces, then appends ` YYYY-MM-DD`. Raises `ValueError` when the cleaned name is empty.
  - `unique_folder(root: Path, name: str) -> Path`: the first of `name`, `name (2)`, `name (3)`, and so on, that doesn't exist.
  - `write_case(pages: Sequence[PageResult], root: Path, name: str, allow_check: bool = False) -> Path`:
    - Raises `ValueError("unsorted pages")` if any page has `category is None` and not `allow_check`.
    - Writes into `root / f".{name}.partial"`, then renames it to `unique_folder(root, name)`. On any exception it deletes the partial folder and re-raises.
    - Files are ordered by `order` within each category. A PDF page is imported with pypdfium2 `import_pages`; an image page is converted with Pillow, as the spike's `write_outputs` does.
    - PHOTO pages: also `2 PHOTO.jpg` (the source image itself, or the page rendered at 200 dpi). Extra photo pages give `2 PHOTO (2).jpg`, and so on.
    - With `allow_check`, CHECK pages go to `CHECK_FILE[reason].pdf`.
    - Returns the final folder.

- [ ] **Step 1: Write the failing tests** (synthetic 1-page PDFs and JPGs made with Pillow):

```python
def test_folder_name_cleaned(): assert folder_name('RINA: KHAN?. ', D) == "RINA KHAN 2026-12-11"
def test_folder_name_empty_raises(): pytest.raises(ValueError, folder_name, ' ?* ', D)
def test_fixed_numbers_even_when_files_missing(tmp_path):
    out = write_case([res(0, Category.PASSPORT), res(1, Category.FATHER_NID)], tmp_path, "X 2026-12-11")
    assert sorted(p.name for p in out.iterdir()) == ["1 PASSPORT.pdf", "6 FATHER NID.pdf"]
def test_photo_also_jpg(tmp_path): assert (out / "2 PHOTO.jpg").exists() and (out / "2 PHOTO.pdf").exists()
def test_pages_follow_order(tmp_path): ...   # two NID pages order [1,0] -> output page 1 is the translation (check by page size marker)
def test_page_count_preserved(tmp_path):     # invariant: pages in == pages out
    assert sum(len(pdfium.PdfDocument(f)) for f in out.glob("*.pdf")) == len(pages)
def test_never_overwrites(tmp_path): write twice -> second folder ends with " (2)"; first untouched
def test_unsorted_refused(tmp_path): pytest.raises(ValueError, write_case, [res(0, None)], tmp_path, "X")
def test_failure_leaves_no_partial(tmp_path, monkeypatch):   # Review Focus 2
    monkeypatch.setattr(pdfium.PdfDocument, "save", boom)
    with pytest.raises(OSError): write_case(pages, tmp_path, "X")
    assert list(tmp_path.iterdir()) == []
def test_check_files_only_with_allow_check(tmp_path): ...
```

- [ ] **Step 2:** Run `uv run pytest tests/test_writer.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `uv run pytest -v`. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: writer saves fixed-numbered category files safely`.

---

### Task 7: CLI and sample evaluation (accuracy gate against the spike)

**Files:**
- Create: `src/docsorter/__main__.py`, `tools/eval_samples.py`, `tools/make_expected.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `read_case`, `OcrEngine`, `sort_case`, `write_case`, `folder_name`.
- Produces:
  - `main(argv: list[str] | None = None) -> int`, with three modes:
    - No args: opens the window (Task 12; until then, prints "window not built yet").
    - `sort IN --out DIR [--threads N] [--dpi D]`: headless run. Writes with `allow_check=True`, prints warnings and the files made, and returns 0.
    - `bench IN [--threads N]`: prints `pages`, `seconds per page`, and `minutes for 30 pages`. Writes nothing.
  - `tools/eval_samples.py IN... [--threads N] [--dpi D] [--cache PATH]`:
    - Truth comes from the file name (the `TRUTH` list copied from `sort_test.py:46-66`) for split folders, and from `samples\expected\<case stem>.csv` (columns `page,category`) for combined PDFs.
    - Prints the spike's summary: s/page, % right, misses as `truth -> guess` counts, and the language tests found.
    - Writes `results\run-<stamp>.csv` and `results\sorted\<case>\`.
    - `--cache` stores OCR lines keyed by `(file, page, dpi[, "mrz"])`, so a rule change re-runs in seconds. The cache stays under `results\`, never in the repo.
  - `tools/make_expected.py SPIKE_CSV`: writes one `samples\expected\<case stem>.csv` per case, from the spike's `guess` column.

- [ ] **Step 1:** Write the failing test: `test_cli_sort_writes_folder(tmp_path)`. It runs `main(["sort", pdf, "--out", str(tmp_path)])` on a 2-page synthetic PDF with `OcrEngine` monkeypatched to a fake, and asserts the exit code is 0 and exactly one folder is created.
- [ ] **Step 2:** Run `uv run pytest tests/test_cli.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `__main__.py`, then the two tools.
- [ ] **Step 4:** Run `uv run pytest -v`. Expected: PASS.
- [ ] **Step 5:** Build the expected files for the merged scans: `uv run python tools/make_expected.py "C:\ALL AI\DOCUMENT SORTER\spike-cpu-ocr\results\run-20261211-113850.csv"`. Expected: two CSVs in `samples\expected\`, with 31 and 45 rows.
- [ ] **Step 6: Accuracy gate.** Run `uv run python tools/eval_samples.py samples\docs_* samples\Merged_Application_Documents.pdf samples\Merged_Application_Documents_3.pdf --cache results\ocr-cache.pkl`.
  - Expected: split folders at least **186/197**, and merged scans **76/76**.
  - Below that, compare per page with the spike CSVs (`run-20261211-113853.csv` / `113850.csv`) and fix the port until the numbers match. Never loosen a test to pass.
- [ ] **Step 7:** Commit: `feat: CLI and sample evaluation matching the spike`. The results and expected CSVs are gitignored; check with `git status`.

---

### Task 8: Early portable build and office-laptop speed check

**Files:**
- Create: `packaging/docsorter.spec`, `packaging/build.ps1`

**Interfaces:**
- Consumes: `docsorter.__main__:main`.
- Produces: `dist\DocumentSorter\DocumentSorter.exe`, a PyInstaller onedir build that includes the RapidOCR ONNX models (collect `rapidocr_onnxruntime` data files) and the pypdfium2 and zxing-cpp binaries. `DocumentSorter.exe bench <pdf>` works with no Python installed.

- [ ] **Step 1:** Write `docsorter.spec` (onedir, console for now; `collect_data_files("rapidocr_onnxruntime")`, `collect_dynamic_libs("pypdfium2")`, `collect_dynamic_libs("zxingcpp")`) and `build.ps1`, which runs `uv run pyinstaller packaging\docsorter.spec --noconfirm`.
- [ ] **Step 2:** Run `powershell -File packaging\build.ps1`, then `dist\DocumentSorter\DocumentSorter.exe bench "C:\ALL AI\DOCUMENT SORTER\samples\Merged_Application_Documents.pdf"`. Expected: about 2 s a page, and the folder is under 300 MB (`(Get-ChildItem dist\DocumentSorter -Recurse | Measure-Object Length -Sum).Sum/1MB`).
- [ ] **Step 3:** Approximate a Core i3: run `bench ... --threads 2` and record the result.
- [ ] **Step 4: User step.** Ask the user to copy `dist\DocumentSorter` to one office i3/i5 laptop and run `DocumentSorter.exe bench <a 30-page scan>`, then send back the "minutes for 30 pages" line.
  - Over 2 min: per the spec, keep accuracy and keep the page-by-page progress (Task 10). Only then try `--dpi 120` or a lower thread count, re-running the Task 7 gate each time.
  - Don't block Tasks 9–11 on this answer.
- [ ] **Step 5:** Commit: `build: portable PyInstaller build for speed checks`.

---

### Task 9: Review state (staff edits)

**Files:**
- Create: `src/docsorter/review.py`
- Test: `tests/test_review.py`

**Interfaces:**
- Consumes: `SortResult`, `PageResult`, `Category`, `CheckReason`.
- Produces `class ReviewState`:
  - `__init__(self, result: SortResult)`
  - `pages: list[PageResult]`, in scan order.
  - `set_category(self, index: int, cat: Category, whole_group: bool = False) -> None`: sets the category and clears `check`. With `whole_group`, it applies to every page sharing `group`.
  - `move_within_file(self, index: int, new_pos: int) -> None`: changes the page's position among the pages of its own category (0-based). `order` values are renumbered so that every page's `order` stays unique.
  - `put_remaining_in_others(self) -> int`: every page with `category is None` becomes OTHERS. Returns how many changed.
  - `files(self) -> list[tuple[Category, int]]`: the categories present, in number order, with page counts.
  - `blockers(self, student_name: str) -> list[str]`. Empty means Save is allowed. Messages:
    - `"{n} pages not sorted"`.
    - `"{n} NID/death pages have no owner"`.
    - `"Type the student's name"` when `student_name.strip()` is empty (Review Focus 3).

- [ ] **Step 1: Write the failing tests.**

```python
def test_blocked_until_every_page_placed(): assert st.blockers("A") == ["1 pages not sorted"]
def test_owner_unknown_blocks(): ...
def test_empty_name_blocks(): assert "Type the student's name" in st.blockers("  ")
def test_whole_group_move(): st.set_category(0, Category.FATHER_NID, whole_group=True); assert {p.category for p in group_pages} == {Category.FATHER_NID}
def test_remaining_to_others_never_automatic():
    assert all(p.category is not Category.OTHERS for p in ReviewState(result).pages)   # sorter never chooses OTHERS
    assert st.put_remaining_in_others() == 2 and st.blockers("A") == []
def test_move_within_file(): ...   # 3 academic pages, move last to pos 0 -> order of academic pages = [2,0,1]; other files unchanged
def test_files_summary(): assert st.files()[0] == (Category.PASSPORT, 1)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_review.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `uv run pytest -v`. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: review state with save blockers and OTHERS button`.

---

### Task 10: Api, background reading, dev bridge

**Files:**
- Create: `src/docsorter/api.py`, `src/docsorter/devserver.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `read_case`, `OcrEngine`, `sort_case`, `ReviewState`, `write_case`, `folder_name`, `default_root`, `LABELS`.
- Produces `class Api`. Every method returns JSON-safe dicts, because pywebview `js_api` and the dev bridge both call it.
  - `__init__(self, ocr_factory: Callable[[], OcrFn] = OcrEngine, today: Callable[[], date] = date.today, root: Path | None = None)`
  - `categories(self) -> list[dict]`: `[{"n": 1, "label": "Passport"}, ...]`, 20 entries.
  - `pick_input(self, folder: bool) -> str | None`: uses `webview.windows[0].create_file_dialog`. Returns None in the dev bridge, where the path is typed in.
  - `start(self, path: str) -> dict`: validates the input with `check_inputs` (an `InputError` gives `{"error": msg}`), then starts a daemon thread and returns `{"total": n}`. The thread runs `read_case(on_page=...)`, which adds a provisional guess (`guess_page`) per page as it is read, then `sort_case`, then `ReviewState`.
  - `state(self) -> dict`: `{"done", "total", "finished", "error", "warnings", "test_line", "student_name", "pages": [{"index", "thumb" (data URL), "category" (n or null), "check", "group", "order"}], "files": [[n, count]], "blockers": [...]}`. Before `finished`, `pages` holds the provisional guesses.
  - `page_image(self, index: int) -> str`: a data URL of the page rendered at 110 dpi.
  - `set_category(self, index: int, n: int, whole_group: bool) -> dict`, `move_within_file(self, index: int, new_pos: int) -> dict` and `put_remaining_in_others(self) -> dict`: each returns `state()`.
  - `save(self, student_name: str) -> dict`: if there are blockers, returns `{"error": "; ".join(blockers)}`. Otherwise returns `{"folder": str}`. Uses `write_case(..., folder_name(name, today))` under `root or default_root()`.
  - `open_folder(self, path: str) -> None`: `os.startfile`.
  - `devserver.serve(api: Api, port: int = 8765) -> None`: a `ThreadingHTTPServer` bound to `("127.0.0.1", port)`. `GET /` serves `ui/`; `POST /api/<method>` with a JSON array of args calls `getattr(api, method)(*args)`, but only for the public methods listed above.

- [ ] **Step 1: Write the failing tests** (fake OCR factory, synthetic PDF):

```python
def test_start_bad_input_returns_error(tmp_path): assert "x.pdf" in Api(fake).start(str(tmp_path / "x.pdf"))["error"]
def test_reading_finishes_and_blocks_save(tmp_path):
    api = Api(fake, root=tmp_path); api.start(pdf); wait_until(lambda: api.state()["finished"])
    s = api.state(); assert s["done"] == s["total"] == 2 and s["blockers"]
def test_save_after_others(tmp_path): api.put_remaining_in_others(); assert Path(api.save("RINA KHAN")["folder"]).exists()
def test_save_without_name_refused(tmp_path): assert "name" in api.save(" ")["error"]
def test_devserver_binds_localhost_only(): ...   # server.server_address[0] == "127.0.0.1"
def test_devserver_rejects_private_method(): ... # POST /api/__init__ -> 404
```

- [ ] **Step 2:** Run `uv run pytest tests/test_api.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. Use one lock around the state; the worker thread catches every exception into `error`.
- [ ] **Step 4:** Run `uv run pytest -v`. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: Api with background reading and dev bridge`.

---

### Task 11: Review screen UI

**Files:**
- Create: `src/docsorter/ui/index.html`, `app.js`, `style.css`

**Interfaces:**
- Consumes: the `Api` methods (Task 10), through `call(method, ...args)`. That uses `window.pywebview.api[method](...args)` when present, otherwise `fetch('/api/'+method, {method: 'POST', body: JSON.stringify(args)})`.
- Produces: the screen from spec 6.3:
  - **Start view:** "Open scan (PDF)" and "Open folder" buttons, plus a path box for the dev bridge.
  - **Top bar:** warnings (red), the language test line, and progress "Reading page 12 of 31".
  - **Left:** thumbnails in scan order, each with a coloured category label. Groups are drawn joined, and CHECK pages are marked in red.
  - **Right:** the selected page, large.
  - **Category picker:** shows the 20 categories, with keys `1`–`9`, `0`=10, and Shift+number for 11–20. Changing the first page of a group asks "Move the whole group?".
  - **Summary panel:** the files to be made with their page counts. Each file's pages can be dragged to reorder them (`move_within_file`).
  - **Buttons:** "Put remaining CHECK pages in OTHERS", the student name field (prefilled from `student_name`), and **Save**, disabled while `blockers` is non-empty, with the blockers shown beside it.
  - **After saving:** the folder path and an "Open folder" button.
  - Poll `state()` every 500 ms until `finished`.
  - Visual details (colours, sizes) are the builder's call. White background, readable at 1366×768.

- [ ] **Step 1:** Write the three files.
- [ ] **Step 2: Check in the browser.**
  - Start the bridge with `uv run python -c "from docsorter.api import Api; from docsorter.devserver import serve; serve(Api())"` (run in the background).
  - Open `http://127.0.0.1:8765` in the built-in browser and type `C:\ALL AI\DOCUMENT SORTER\samples\Merged_Application_Documents.pdf`.
  - Expected:
    - The progress counts up to 31, and the thumbnails fill in.
    - The NID groups show owners.
    - Save is disabled until the CHECK pages are handled.
    - Pressing a number key changes a page's label.
    - Dragging reorders a file in the summary.
    - Save writes the folder into a temp root (start the Api with `root=` a scratch folder).
  - Take a screenshot.
- [ ] **Step 3:** Also check at 1366×768 (`resize_window`): nothing is cut off, and the Save button is visible.
- [ ] **Step 4:** Stop the bridge process, then commit: `feat: review screen`.

---

### Task 12: Desktop window, installer, acceptance

**Files:**
- Create: `src/docsorter/app.py`, `packaging/installer.iss`
- Modify: `src/docsorter/__main__.py` (no-arg mode opens the window), `packaging/docsorter.spec` (windowed exe, plus the `ui/` data), `packaging/build.ps1` (adds the Inno Setup step)

**Interfaces:**
- Consumes: `Api`, `ui/index.html`.
- Produces:
  - `run_window(threads: int = 4) -> None`: `webview.create_window("Document Sorter", url=<path to ui/index.html>, js_api=Api(...), width=1366, height=860)`, then `webview.start(gui="edgechromium", http_server=True)`. pywebview's own server binds to 127.0.0.1.
  - `DocumentSorterSetup.exe`: Inno Setup with `PrivilegesRequired=lowest`, installing to `{localappdata}\Programs\DocumentSorter`. Adds a Start-menu and desktop shortcut. No internet, no admin rights.

- [ ] **Step 1:** Implement `app.py` and the no-arg mode. Then run `uv run docsorter`. Expected: the window opens and the merged-scan flow from Task 11 works in it, including the native file dialog.
- [ ] **Step 2:** Switch the spec to a windowed exe and keep `DocumentSorter.exe sort|bench` working: build a separate console exe `docsorter-cli.exe` in the same onedir. Write `installer.iss`. If `iscc` is on PATH, `build.ps1` runs it; otherwise it zips `dist\DocumentSorter` as the portable fallback and says so.
- [ ] **Step 3:** Build, then install as the current user and run once from the Start menu.
  - Expected: no admin prompt, and the installer is under about 300 MB.
  - RAM during reading stays under about 1.5 GB (Task Manager, or `Get-Process DocumentSorter | select WS`).
- [ ] **Step 4: Acceptance.**
  - Re-run the Task 7 gate (at least 186/197, 76/76) and `uv run pytest -v` (all pass).
  - Write `docs\RELEASE-NOTES.md` with:
    - the accuracy numbers;
    - the speed on this PC and on the office laptop (from Task 8, if known);
    - the document types still not covered by real samples: death certificates, Alim/Dakhil, TOEFL, PTE and TOPIK.
  - Tell the user these need sample scans before v1 is called done (spec 9).
- [ ] **Step 5:** Commit: `feat: desktop window and per-user installer`. Don't push: the user hasn't given the repo yet.
