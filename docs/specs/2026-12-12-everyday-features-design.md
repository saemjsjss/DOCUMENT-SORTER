# Document Sorter v0.2 — everyday features (short design)

Approved by the user 2026-12-12 ("sounds right, go ahead").

## Why
Staff tested v0.1 on two office PCs. It is fast enough (under 2 min per scan on ASHIR's PC) and sorts
correctly, but it lacks things people expect from normal software. The biggest gap: it always saves to
`Documents\Sorted Students`, so staff must move each folder by hand to where students' files are kept.

## Goals
1. **Choose the save folder.** A "Save to: <folder>" line by the Save button with a **Change…** button that
   opens the Windows folder picker. The choice is remembered per PC (settings file in
   `%APPDATA%\DocumentSorter\settings.json`). Default stays `Documents\Sorted Students`.
2. **Drag and drop.** Dropping a PDF or a folder on the window starts sorting it, the same as Open.
3. **Cancel.** A Cancel button while pages are read; it stops reading and returns to the start screen.
4. **Close warning.** Closing the window with a scan open and not saved asks "Leave without saving?".
5. **Rotate.** A Rotate button (and the R key) turns the selected page 90° clockwise. The thumbnail, the big
   view and the saved PDF/JPG all come out turned.
6. **About.** An About button shows the version (0.2.0) so staff can tell which PCs have an old copy.

## Non-goals
No auto-update, no settings screen beyond the save folder, no change to sorting rules, no internet.

## Anti-goals
Losing a student's pages; saving somewhere staff did not pick; a dialog on every close when nothing is open.

## Approaches
- **Chosen: native pywebview features.** Folder picker via `create_file_dialog(FOLDER_DIALOG)`; drop via
  pywebview's DOM drop event (`pywebviewFullPath` gives the real path; a browser alone cannot); close warning
  via the `closing` event plus `create_confirmation_dialog`. Fits the existing app, no new dependencies.
- Rejected: browser-only handling (HTML drop has no file path; `beforeunload` cannot stop the app window).
- Rejected: a separate settings window — one folder setting does not need a screen.

## Decisions left to the builder (made as my calls)
- Settings file is plain JSON; a missing or broken file falls back to defaults.
- If the chosen folder is missing at save time (e.g. a network drive offline), Save shows the error; nothing
  half-saved (existing behaviour of `write_case`).
- Cancel is checked between pages, so it stops within one page (~2 s).
- Rotation is stored per page (0/90/180/270) and applied at save: PDF pages by page rotation, images by
  turning the picture. No re-reading of text after a turn; staff fix the category by hand if needed.
- Drag-and-drop and the close warning live only in the app window; the dev browser page keeps the Open
  buttons and path box.
