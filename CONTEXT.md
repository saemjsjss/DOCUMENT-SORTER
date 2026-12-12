# Document Sorter

Sorts the pages of one student's application into one PDF per document category, offline, so
consultants can upload or submit each category on its own. It sorts only; checking documents
is PEERDOC's job.

## Language

**Case**:
One student's complete set of application pages, given as one combined PDF or a folder of
PDFs and phone photos. Always exactly one student.
_Avoid_: file, application, student file

**Page**:
One page of an input PDF, or one input image.

**Category**:
One of the 20 fixed groups a Page is sorted into, each with a fixed number that is the same for
every Case: 1 Passport, 2 Photo, 3 Birth Certificate, 4 Student NID, 5 Family Cert, 6 Father NID,
7 Mother NID, 8 Father Death Cert, 9 Mother Death Cert, 10 Academic Cert, 11 Bank Statement,
12 Trade Licence, 13 IELTS-TOPIK, 14 Affidavit, 15 ID Card-CV, 16 Income Tax,
17 Personal Statement-Study Plan, 18 ECA, 19 Recommendation Letter, 20 Others.
_Avoid_: document type, kind, label

**Category PDF**:
The output file holding every Page of one Category for a Case, named `<number> <NAME>.pdf`
(e.g. `6 FATHER NID.pdf`). Photo is saved as a PDF and also as `2 PHOTO.jpg`.
_Avoid_: bundle, split, part

**Others**:
The Category for Pages that fit none of the other 19 (blank page, police clearance, duplicate).
Only staff put a Page there during Review; the sorter never does. No Page is ever dropped.

**Bank Statement**:
The Category holding the Bank Solvency letter and the Bank Statement together.

**Trade Licence**:
The trade licence (translation + original, or only the original), the TIN certificate, and the
sponsor's employment certificate. The student's own employment certificate goes in ID Card-CV.

**Income Tax**:
The Category holding the challan, the acknowledgement and the income tax certificate together.

**Academic Cert**:
Only major exams (SSC, HSC, Alim, Dakhil, Diploma, undergraduate, graduate) with their
e-Apostilles. Not ECA, CV, statement or recommendation letters.

**Scan order**:
Pages inside each Category PDF keep the order they were scanned in (staff scan the highest exam
first), except that a NID's translation goes before its original. Staff can reorder during Review.

**Translation page**:
A Page that translates another Page; it belongs to the Category of the Page it translates.

**Owner**:
Whose document a Page is: the Student, the Father or the Mother. Decides between Student NID,
Father NID/Death Certificate and Mother NID/Death Certificate.

**Reference names**:
The student's, father's and mother's names that Owners are decided from: taken from the
Passport first, then the Birth Certificate, then the Student NID.

**Guess**:
The Category (and Owner) the app proposes for a Page before Review.
_Avoid_: prediction, classification

**Review**:
The step where staff see every Page as a thumbnail with its Guess and correct any wrong Guess
before the Category PDFs are saved.
