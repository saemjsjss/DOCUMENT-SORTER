"""A read case -> a category (or a CHECK reason) for every page, in the spike's order."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from hklv_extract.classify import classify_page

from .categories import Category, CheckReason
from .owners import ENGLISH_LINES, display_name, group_and_assign, group_category, reference_names
from .page_rules import guess_page
from .reader import PageSource, ReadCase
from .sequence import apply_continuations

PAGE1_WARNING = "Page 1 is not a passport - check the scan order"


@dataclass
class PageResult:
    index: int
    src: PageSource
    thumb_jpeg: bytes
    lines: int
    category: Category | None
    check: CheckReason | None
    group: int | None
    order: int
    rotation: int = 0  # degrees clockwise staff turned the page on the review screen


@dataclass
class SortResult:
    pages: list[PageResult]
    warnings: list[str]
    test_line: str
    student_name: str


def sort_case(case: ReadCase, today: date) -> SortResult:
    readings = [p.reading for p in case.pages]
    classes = [classify_page(r, today) for r in readings]
    refs = reference_names(readings, classes)
    guesses = [guess_page(r, today, refs["student"]) for r in readings]
    cats: list[Category | None] = [g.category for g in guesses]
    check: list[CheckReason | None] = [None] * len(readings)
    group_of: list[int | None] = [None] * len(readings)

    groups, owner_warnings = group_and_assign(readings, guesses, refs)
    for gid, g in enumerate(groups):
        gc = group_category(g)
        for x in g.pages:
            cats[x] = gc
            group_of[x] = gid
            if gc is None:
                check[x] = CheckReason.OWNER_UNKNOWN

    cats = apply_continuations(readings, [g.kind for g in guesses], cats)
    for k, c in enumerate(cats):
        if check[k] is CheckReason.OWNER_UNKNOWN:
            cats[k] = None  # a NID with no owner is never taken over by a neighbouring document
        elif c is None:
            check[k] = CheckReason.NOT_SORTED

    # Scan order, except a NID / death document's translation goes before its original.
    order = list(range(len(readings)))
    for g in groups:
        pos = sorted(order[x] for x in g.pages)
        ranked = sorted(g.pages, key=lambda x: (len(readings[x].lines) < ENGLISH_LINES, x))
        for x, o in zip(ranked, pos):
            order[x] = o

    warnings = [PAGE1_WARNING] if not case.page1_is_passport else []
    warnings += owner_warnings
    unsorted = sum(1 for c in check if c is CheckReason.NOT_SORTED)
    if unsorted:
        warnings.append(f"{unsorted} pages not sorted")

    test = next((g.test for g in guesses if g.test is not None), None)
    test_line = (f"{test.test}: {test.score}" if test.score else test.test) if test else ""

    pages = [PageResult(index=k, src=p.src, thumb_jpeg=p.thumb_jpeg, lines=len(p.reading.lines), category=cats[k],
                        check=check[k], group=group_of[k], order=order[k]) for k, p in enumerate(case.pages)]
    return SortResult(pages=pages, warnings=warnings, test_line=test_line, student_name=display_name(classes))
