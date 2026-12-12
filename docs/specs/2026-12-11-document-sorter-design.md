# Document Sorter: design

Date: 2026-12-11. Status: draft for the owner's approval.

## 1. Why this exists

At the HKLV / Hangeul office a student brings all their documents. Staff scan the whole pile into
**one PDF**, then someone splits it by hand into one file per document (passport, NIDs, bank
statement...) and uploads those files to the student's Drive folder and the university portals.
That splitting is slow and repetitive. Document Sorter does it automatically: drop in the combined
scan, check the guesses on one screen, save a folder of correctly named files.

It **sorts only**. It never judges whether a document is valid, expired or matching: that is
PEERDOC's job.

## 2. Goals, non-goals, anti-goals

**Goals**
- One student's combined scan (or a folder of PDFs and phone photos) in, one folder of named
  category files out.
- Runs fully offline on the office's ordinary laptops: Windows 10/11, Core i3/i5 8th gen or newer,
  8 GB RAM, **no GPU, no internet**. Installed once (from USB or a shared folder).
- At most 2 minutes for a 30-page scan; at least 80% of pages in the right category before the
  staff member corrects anything. (The spike reached 94% and about 2 s per page; see section 10.)
- A review screen where staff see every page as a thumbnail with its guess and can fix any guess
  before saving.

**Non-goals**
- Checking documents (expiry, names matching, amounts). PEERDOC does that.
- Several students in one scan. One run = exactly one student.
- Uploading to Drive or portals. It saves to a local folder; staff upload as today.
- Reading Bangla or Korean text. The small offline reader cannot; rules are built around English
  text, layout and page order instead.
- A phone or web version.

**Anti-goals (would make it a failure even if it "works")**
- **Losing a page.** Every input page must end up in exactly one output file. Pages the sorter
  cannot place go to a CHECK file, never dropped.
- **Sending student documents anywhere.** No network calls at all; no telemetry, no cloud OCR.
  Student documents never go to GitHub (test samples stay on the office PC only).
- **Silently wrong owners.** If it cannot tell whose NID a page is, it says so (CHECK file and a
  warning on the review screen) instead of guessing father vs mother.
- Needing a powerful PC or a GPU.

## 3. Words used in this document

These follow `CONTEXT.md` in this folder, updated by the owner's decisions of 10-11 Dec 2026.

- **Case**: one student's full set of pages, given as one combined PDF or a folder of PDFs/images.
- **Page**: one page of an input PDF, or one input image.
- **Category**: one of the fixed output groups in section 4.
- **Category file**: the output file holding every page of one category for a case.
- **Translation page**: an English translation of another page; it belongs to the category of the
  page it translates.
- **Owner**: whose NID / death certificate a page is: student, father or mother.
- **Reference names**: the student's, father's and mother's names that owners are decided from.
- **Guess**: the category (and owner) the app proposes before review.
- **Review**: the screen where staff confirm or correct every guess before saving.

## 4. Categories and output files (decided by the owner)

Output is one folder per case, named after the student (see 6.5), holding these files in this
order. A category with no pages produces no file.

| # | File name | What goes in it |
|---|---|---|
| 1 | PASSPORT | Passport data page |
| 2 | PHOTO | Passport-size photo |
| 3 | BIRTH CERTIFICATE | Birth certificate (Bangla, English or both; no translation) |
| 4 | STUDENT NID | Student's NID: English translation + original |
| 5 | FAMILY CERT | Family / relationship certificate |
| 6 | FATHER NID | Father's NID: translation + original |
| 7 | MOTHER NID | Mother's NID: translation + original |
| 8 | FATHER DEATH CERT | Father's death certificate (only original; no translation) |
| 9 | MOTHER DEATH CERT | Mother's death certificate (only original) |
| 10 | ACADEMIC CERT | **Only major exams**: SSC, HSC, Alim, Dakhil, Diploma, undergraduate, graduate certificates, transcripts and mark sheets, each with its e-Apostille. Not ECA, CV, statement or recommendation letters. |
| 11 | BANK STATEMENT | Bank solvency certificate + bank statement (all pages) |
| 12 | TRADE LICENCE | Trade licence (translation + original, or only original) **plus the TIN certificate**, plus the **sponsor's** employment certificate when the sponsor is employed |
| 13 | IELTS-TOPIK | Any language test result: IELTS, TOEFL, PTE, TOPIK, CEFR-type (e.g. British Council EnglishScore, LanguageCert), all pages of it |
| 14 | AFFIDAVIT | Affidavits (e.g. same-person affidavit) |
| 15 | ID CARD-CV | Student ID card, CV, **the student's own employment certificate** (owner's answer) |
| 16 | INCOME TAX | Income tax return acknowledgement, challan, tax certificate |
| 17 | PERSONAL STATEMENT-STUDY PLAN | Statement of purpose, personal statement, study plan |
| 18 | ECA | Extra-curricular certificates: participation, volunteering, achievement, training, sports, scouts, debate |
| 19 | RECOMMENDATION LETTER | Recommendation letters |
| 20 | OTHERS | Pages that fit none of the 19 (blank page, police clearance, duplicate, sponsor letter...). Owner's answer. Only staff put pages here (see 6.4). |
| — | CHECK - NOT SORTED | On screen only: pages the sorter could not place (review screen forces a decision; see 6.4) |

File name format: `<#> <NAME>.pdf`, e.g. `6 FATHER NID.pdf`. The number is the **fixed number from
this table**, so "Father NID" is always file 6 for every student, even when other files are
missing. (The spike numbered only the files present; the fixed number is the owner's Drive habit
and is easier to scan.) `/` in the owner's names is written `-` because Windows forbids `/`.

The Photo is saved as a PDF like everything else **and** as `2 PHOTO.jpg` (portals ask for a JPG).

Language test name and score are shown on the review screen (e.g. "IELTS, overall 6.5") for the
staff member's information only; they are never used to sort and never used to pass/fail anything.

## 5. Approaches considered

1. **Small offline OCR + rule engine, Python, desktop window (chosen).** PP-OCRv4 mobile models
   run through ONNX Runtime on the CPU (about 16 MB of models), page rules adapted from PEERDOC,
   plus scan-order rules. The spike proved it: 94% on 197 split pages, all 76 pages of two real
   scans, about 2 s per page on 4 CPU threads. Reuses PEERDOC's proven rule code directly.
2. **PEERDOC's GPU pipeline (PaddleOCR-VL in WSL).** More accurate reading, reads layout, but needs
   an NVIDIA GPU and WSL. The office laptops have neither. Rejected.
3. **Rewrite in Rust (e.g. Tauri + ONNX Runtime).** Smaller, faster installer, but throws away the
   PEERDOC rule code and the spike, and the slow part (OCR) is ONNX either way, so speed barely
   changes. Rejected for now; can be revisited once the rules are stable.
4. **Cloud OCR / AI (Google Vision, Claude).** Best reading of Bangla, but sends student documents
   off the PC and needs internet. Violates the anti-goals. Rejected.

**Builder's call, recorded:** approach 1. The owner asked for the design to be written; they did
not pick the approach themselves.

## 6. How it works

### 6.1 Reading pages
- PDFs rendered with pypdfium2 at **150 dpi**; images (JPG/PNG/HEIC is not required) scaled to the
  same size. Phone photos are not straightened in v1.
- **Folder input** (builder's call): files are ordered passport file first, then by name. The
  scan-order joining rules in 6.2 never join pages across two different files. The combined-scan
  path is the main one; folder input is for cases already split or photographed.
- Each page goes through RapidOCR (PP-OCRv4 mobile det + rec + cls ONNX, bundled, CPU only,
  4 threads by default, adjustable). Barcodes/QR read with zxing-cpp (NID QR codes help spot NIDs).
- **Page 1 shortcut:** the passport is always page 1 (owner's rule). Read only the bottom 40% of
  page 1 first (the MRZ lines); if it is a passport, stop there. If not, read the whole page; if it
  is still not a passport, show the warning "Page 1 is not a passport - check the scan order".
- A page with fewer than 3 text lines but real picture content is a photo candidate.
- Reading runs in a background worker; the review screen fills in page by page while it works.

### 6.2 Sorting rules, in order
Text is matched in two forms: as read, and **squashed** (letters and digits only, no spaces),
because the small reader often runs words together ("BOARDOFINTERMEDIATEANDSECONDARYEDUCATION")
and garbles letters ("Eoucation", "3ntermediate").

1. **Per-page signature** using PEERDOC's `classify_page` order (most specific first; first match
   wins): passport MRZ, e-Apostille, FRC, trade licence, birth certificate, challan, tax
   acknowledgement, tax certificate, TIN, return of income, NID, bank statement / solvency,
   employment, transcript, academic certificate, language test, otherwise unsorted.
2. **Language tests**: the separate detector from the spike (`language_tests.py`). A page counts
   only with the test's name **and** an official-report-only marker (candidate number, Test Report
   Form, verify line...) **and** 2+ layout markers, so a CV quoting "IELTS 6.5" does not count.
3. **Spaceless rules** for what PEERDOC's spaced patterns miss:
   - Academic: an exam board / university / polytechnic issuer (fuzzy: "BOARD" + "NTERMEDIATE" or
     "ECHNICAL"...) **and** a certificate-only phrase (duly passed, this is to certify, certificate
     examination, transcript, mark sheet, roll/registration no.).
   - Bank: "BANK" + account/balance + a solvency phrase.
   - Employment certificate: "to whom it may concern" / "certification" + working/designation words.
     **Whose job it is** (builder's call): the employee name on the certificate is compared with the
     student's name (same spelling-distance rule as owners, 6.2 step 7). Student's own → ID CARD-CV;
     anyone else, or no name read → TRADE LICENCE (the sponsor's case is the common one).
4. **Personal papers** before academic, because they mention SSC/HSC and universities:
   recommendation letter, statement/study plan, CV/ID card (strong headings, or contact details +
   profile/skills words), ECA (a "this is to certify / presented to" certificate with
   participation/volunteer/award/training words that is **not** an exam certificate).
   An academic guess on a page with no major-exam words becomes ECA.
5. **An affidavit that talks about a NID is an Affidavit**, never a NID.
6. **Scan-order rules** (owner's rules + what real scans showed):
   - A NID / death certificate comes as **English translation first, then the original right after
     it**. The page after a NID translation that is mostly unreadable (Bangla) joins it. Real scans
     sometimes have the original first: two neighbouring NID pages with the same owner are one
     document.
   - Trade licence: translation then original, or only the original; the page after a trade
     licence or employment page that could not be sorted is its original. TIN pages join Trade
     Licence.
   - A bank statement's following transaction-table pages join Bank Statement.
   - A language test's following page with score/CEFR words joins IELTS-TOPIK.
   - The next unreadable page after a CV, statement or ECA certificate joins it (multi-page papers),
     unless it is itself a certificate.
   - Birth certificate, trade licence or death certificate printed in English or bilingual has no
     translation.
7. **Owners** (decided after all pages are read, so order does not matter):
   - Reference names: student from the passport MRZ, else the birth certificate; father and mother
     from the birth certificate, and from the student's own NID translation ("Father", "Mother").
   - Each NID / death document's English "Name" is compared with the reference names (spelling
     distance at most about a third of the name, after removing MD / MOHAMMAD and punctuation).
   - There are 2-3 NIDs or 1-2 death certificates, one per person. If exactly one person is missing
     and exactly one document is unclaimed, it belongs to that person (never "student" for a death
     certificate).
   - NIDs and death certificates form **one pool** (builder's call): a parent may have a death
     certificate, a NID, or both (both then go to that parent's own files, matched by name).
     The "one person missing" inference runs over the whole pool.
   - More than 3 NID/death documents, or two documents claiming the same person: warning on the
     review screen. Unclaimed documents stay "owner unknown".

### 6.3 Review screen
- One window. Left: thumbnails of every page in scan order, each with its guessed category as a
  coloured label; pages joined into one document are drawn as a group. Right: the selected page
  large, readable.
- Changing a guess: click a page, pick a category (and owner for NIDs) from a short list, or use
  number keys. Changing the first page of a group asks whether to move the whole group.
- Pages can be dragged to change their order inside a file (for the academic order, 6.4).
- Top of the screen: warnings (page 1 not a passport, 4 NIDs found, owner unknown, unsorted pages)
  and the language test result line.
- A summary panel lists the files that will be created and their page counts.

### 6.4 Saving
- **Save is blocked while any page is unsorted or any NID / death certificate owner is unknown**: the staff member
  must place every page. (No page ever silently ends up in CHECK on the final output; CHECK exists
  only on screen.)
- **OTHERS** (owner's answer): a page that fits none of the 19 goes to file 20 OTHERS. The sorter
  never puts a page there by itself (builder's call), because a real document it failed to read
  would then hide in OTHERS; it leaves the page in CHECK and the staff member picks OTHERS. A
  button "Put remaining CHECK pages in OTHERS" does it in one click once they have looked.
- Pages inside each file keep the scan order, except that a NID's translation is put before its
  original (the owner's convention) when the scan had them the other way round.
- **Academic order** (owner's answer): staff scan the highest exam first: undergraduate, then HSC
  (or Diploma / Alim), then SSC (or Dakhil), each followed by its e-Apostille. The sorter keeps that
  scan order and does not reorder academic pages in v1; staff fix a rare wrong order by dragging
  pages on the review screen.
- Writes the files into a new folder; never overwrites an existing folder (adds " (2)").
- After saving: "Open folder" button.

### 6.5 Output folder
- Default location: a configurable "Sorted" folder (default `Documents\Sorted Students`).
- Folder name: the student's name from the passport MRZ, e.g. `RINA KHAN`, plus the date
  (`RINA KHAN 2026-12-11`). If no name was read, the staff member types it before saving.

## 7. Code reuse from PEERDOC

PEERDOC (`C:\Users\user\Documents\PEERDOC`) has the page rules (`hklv_extract.classify`,
`hklv_extract.text`) and the page data model (`hklv_ocr.reading.PageReading`, which has no Paddle
dependency). Document Sorter is its **own repo**, so these modules are **copied in** (vendored)
with a note of the PEERDOC version they came from, not imported from PEERDOC's folder. Changes to
the copied rules stay in Document Sorter; PEERDOC's rules are not edited for this project
(PEERDOC rule changes follow its own RULES-vN process).

The spike (`spike-cpu-ocr\sort_test.py`, `language_tests.py`) is throwaway; its rules are the
reference for the real implementation and its results are the accuracy baseline.

## 8. Packaging and install

- Python 3.12, packaged into a single Windows installer (or a portable folder) that includes
  Python, the ONNX models and every library. No internet needed to install or run.
- Window: a local web page shown in a native window (pywebview over Edge WebView2, already part of
  Windows 10/11), served by a small local server bound to 127.0.0.1 only.
  **Builder's call**; a Qt (PySide6) window is an acceptable alternative if WebView2 causes trouble.
- Target installer size under about 300 MB; RAM use under about 1.5 GB while reading.

- **Updates** (builder's call): the rules are part of the program; a new version is installed
  by running the new installer from the office shared folder or USB. Installs per user, no admin
  rights. No auto-update and no network.

## 9. Testing

- Test cases are real student scans kept only on the office PC in `samples\` (never committed).
  Two kinds: split folders (file names give the right answers, so accuracy is measured) and real
  combined scans (checked by eye against the output).
- A test command prints, per case: pages, seconds per page, % right, the missed pages, and writes
  the output folder, like the spike.
- Unit tests use small synthetic text pages (no real student data in the repo).
- **Speed on a real office laptop is measured early** (first milestone that reads pages), on a
  Core i3/i5 laptop of the office. Builder's call if it misses 2 min / 30 pages: keep accuracy,
  show progress page by page, and only then try lower dpi or partial reading, re-measuring
  accuracy on the samples each time.
- Not yet covered by real samples: death certificates, Alim/Dakhil certificates, TOEFL, PTE and
  TOPIK results. These must be tested before calling v1 done.

## 10. Where the spike left it (11 Dec 2026)

- 7 split students, 197 pages: 94% right; about 1.8-2.1 s per page (on the office's strong PC with
  4 threads; a Core i3 will be slower and must be measured).
- 2 real combined scans, 76 pages: every page in the right file, judged from the read text.
- Known remaining misses: NIDs whose translation carries trade-licence words, birth certificate and
  family certificate second pages, pages with no readable text (blank-looking scans), one
  statement page read as CV.

## 11. Left to the builder

- Internal code structure, module names, test framework.
- Exact pattern lists, as long as the spike's results are matched or beaten on the samples.
- Thumbnail size, colours, keyboard shortcuts.
- Installer tool.
