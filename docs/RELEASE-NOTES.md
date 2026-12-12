# Document Sorter 0.2.1 (13 Dec 2026)

Fixes from a code review of 0.2.0.

- **Right page in the big view:** pressing the arrow keys quickly could leave the big view showing an
  earlier page than the one highlighted. It now always shows the highlighted page.
- **A failed read no longer traps the screen:** if a scan cannot be read, an "Open another scan"
  button takes staff back to the start, and closing the app no longer warns about unsaved work.
- **Saving again replaces the saved copy:** after Save, any change (a category, a rotation, the name)
  turns the button into "Save changes (replaces the saved copy)" and closing warns again. Saving
  replaces the earlier folder instead of making a second "(2)" folder. If the save folder was changed
  in between, the first copy is kept. "Sort next student" fully closes the saved student.

# Document Sorter 0.2.0 (12 Dec 2026)

Everyday features asked for after testing 0.1.0 on two office PCs (under 2 min per scan on ASHIR's PC).

- **Choose where to save:** "Save to: <folder>" next to Save, with **Change…** to pick any folder
  (a shared folder, Google Drive, a USB drive). Each PC remembers its choice.
- **Drag and drop:** drop a PDF or a folder onto the window to start.
- **Cancel:** stops reading and goes back to the start screen.
- **Close warning:** closing with a student open and not saved asks "Leave without saving?".
- **Rotate:** the Rotate button or the R key turns the selected page clockwise; the saved PDF and JPG
  come out turned too.
- **About:** shows the version number and the save folder.

## Copying the app to another PC
Windows blocks files copied from a download or a network share. After copying the DocumentSorter
folder, open PowerShell inside it and run once:
`Get-ChildItem -Recurse | Unblock-File`

# Document Sorter 0.1.0 (12 Dec 2026)

First working version, built from the design of 11 Dec 2026.

## What it does
Open one student's combined scan (or a folder of PDFs and photos). Every page gets a category on
the review screen; staff fix any guess, then Save writes `<Documents>\Sorted Students\<NAME> <date>`
with the 20 fixed-numbered files (`1 PASSPORT.pdf` ... `20 OTHERS.pdf`, plus `2 PHOTO.jpg`).
Fully offline: no internet, no GPU.

## Measured on the office's strong PC
- Accuracy before any correction: 7 split students 186/197 pages (94%); the two real combined
  scans 76/76. Same as the test version (spike).
- Speed (packaged app): 2.3 s a page = 1.2 min for 30 pages with 4 threads; 1.4 min with 2 threads.
- Memory: about 500 MB while reading a 45-page scan.
- App folder: 284 MB (zip: 128 MB).

## Not measured yet
- Speed on an ordinary office laptop (Core i3/i5). Run on one laptop:
  `docsorter-cli.exe bench "<a 30-page scan>.pdf"` and send back the "minutes for 30 pages" line.
- The installer: `packaging\installer.iss` is written but Inno Setup is not installed on the build
  PC, so the build makes `dist\DocumentSorter-portable.zip` instead (unzip, run DocumentSorter.exe).

## Not yet covered by real sample scans (needed before calling v1 done)
Death certificates, Alim/Dakhil certificates, TOEFL, PTE and TOPIK results.

## Known misses on the samples (staff fix these on the review screen)
- Birth certificate and family certificate second pages left unsorted.
- A few NIDs whose translation mentions a trade licence read as Trade Licence.
- One statement page read as CV; one TIN filed under Income Tax by its Drive name but sorted to
  Trade Licence by the office rule.

## Update
Run the newer setup (or unzip the newer portable folder over the old one). No admin rights needed.
