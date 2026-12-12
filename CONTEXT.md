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
One of the fixed groups a Page is sorted into: Passport, Birth Certificate, Student NID,
Father NID/Death Certificate, Mother NID/Death Certificate, FRC, Bank, Trade License,
Employment Certificate, TIN, Income Tax, Academic, IELTS/TOPIK, Affidavit, Photo, Others.
_Avoid_: document type, kind, label

**Category PDF**:
The output file holding every Page of one Category for a Case. Photo is saved as a JPG instead.
_Avoid_: bundle, split, part

**Others**:
The Category for Pages that fit no other Category (CV, statement of purpose, recommendation
letters, blank pages). No Page is ever dropped.

**Bank**:
The Category holding the Bank Solvency letter and the Bank Statement together.

**Income Tax**:
The Category holding the challan, the acknowledgement and the income tax certificate together.

**Academic**:
The Category holding every e-Apostille, academic certificate and transcript of a Case together,
in one Category PDF.

**Standard order**:
The fixed order of Pages inside each Category PDF. It is the same for every Case, however the
staff scanned or arranged the input.
_Avoid_: scan order, input order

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
