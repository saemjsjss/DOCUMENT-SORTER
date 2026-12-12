"""Whose document is it: names, NID / death certificate grouping and owners."""

from __future__ import annotations

import re

from hklv_extract.text import levenshtein

MAX_NAME_DISTANCE = 0.34  # spelling distance at most about a third of the name


def norm_name(name: str | None) -> str:
    """Letters only, without MD / MOHAMMAD (as in the spike, so results match its baseline)."""
    return re.sub(r"[^A-Z]", "", (name or "").upper().replace("MD", "").replace("MOHAMMAD", ""))


def name_distance(a: str, b: str) -> float:
    return levenshtein(a, b) / max(len(a), len(b))


def same_person(name: str, ref: str) -> bool:
    """`ref` is already norm_name'd. Tries the name as written and with its words reversed."""
    if not ref:
        return False
    words = [w for w in re.split(r"[\s.,]+", name or "") if w]
    for candidate in (norm_name(" ".join(words)), norm_name(" ".join(reversed(words)))):
        if candidate and name_distance(candidate, ref) <= MAX_NAME_DISTANCE:
            return True
    return False


# ---------- NID / death certificate groups ----------

from dataclasses import dataclass  # noqa: E402
from typing import TYPE_CHECKING, Literal  # noqa: E402

from hklv_extract.classify import PageClass, PageKind  # noqa: E402
from hklv_extract.text import find_labeled  # noqa: E402
from hklv_ocr.reading import PageReading  # noqa: E402

from .categories import Category  # noqa: E402

if TYPE_CHECKING:
    from .page_rules import PageGuess

Owner = Literal["student", "father", "mother", "unknown"]
PEOPLE: tuple[Owner, ...] = ("student", "father", "mother")
OWNED = {PageKind.NID, PageKind.DEATH_CERTIFICATE}
ENGLISH_LINES = 30  # a translation has plenty of English text; an original (mostly Bangla) has little
NAME_LABEL = r"(?<!Father's )(?<!Mother's )(?<!Father )(?<!Mother )Name"


@dataclass
class NidGroup:
    pages: list[int]
    owner: Owner
    death: bool


def _label(page: PageReading, *labels: str) -> str | None:
    found = find_labeled(page, list(labels))
    return found.value if found else None


def reference_names(readings: list[PageReading], classes: list[PageClass]) -> dict[str, str]:
    refs = {"student": "", "father": "", "mother": ""}
    for p, c in zip(readings, classes):
        if c.kind == PageKind.PASSPORT and c.mrz is not None and not refs["student"]:
            refs["student"] = norm_name(" ".join(x for x in (c.mrz.given_names, c.mrz.surname) if x))
        if c.kind == PageKind.BIRTH_CERTIFICATE:
            refs["father"] = refs["father"] or norm_name(_label(p, r"Father'?s?\s*Name", r"\bFather\b"))
            refs["mother"] = refs["mother"] or norm_name(_label(p, r"Mother'?s?\s*Name", r"\bMother\b"))
            refs["student"] = refs["student"] or norm_name(_label(p, r"(?<!Father's )(?<!Mother's )Name"))
    return refs


def display_name(classes: list[PageClass]) -> str:
    for c in classes:
        if c.kind == PageKind.PASSPORT and c.mrz is not None:
            return " ".join(x for x in (c.mrz.given_names, c.mrz.surname) if x).upper().strip()
    return ""


def _owner(page: PageReading, refs: dict[str, str]) -> Owner:
    name = norm_name(_label(page, NAME_LABEL))
    if not name:
        return "unknown"
    best: Owner = "unknown"
    dist = 1.0
    for who in PEOPLE:
        ref = refs[who]
        if ref:
            d = name_distance(name, ref)
            if d < dist:
                best, dist = who, d
    return best if dist <= MAX_NAME_DISTANCE else "unknown"


def group_and_assign(readings: list[PageReading], guesses: list[PageGuess],
                     refs: dict[str, str]) -> tuple[list[NidGroup], list[str]]:
    """Group NID / death pages (translation first, then its original) and decide each owner.
    Fills refs["father"] / refs["mother"] from the student's own NID translation when missing."""
    n = len(readings)
    raw: list[list[int]] = []
    i = 0
    while i < n:
        if guesses[i].kind in OWNED and guesses[i].test is None:
            g = [i]
            nxt = i + 1
            if (nxt < n and readings[nxt].source_file == readings[i].source_file
                    and len(readings[i].lines) >= ENGLISH_LINES and len(readings[nxt].lines) < ENGLISH_LINES
                    and guesses[nxt].kind in OWNED | {PageKind.IGNORED} and guesses[nxt].test is None):
                g.append(nxt)
            raw.append(g)
            i = g[-1] + 1
        else:
            i += 1

    for g in raw:
        if _owner(readings[g[0]], refs) == "student":
            p = readings[g[0]]
            refs["father"] = refs["father"] or norm_name(_label(p, r"Father'?s?\s*(?:Name)?"))
            refs["mother"] = refs["mother"] or norm_name(_label(p, r"Mother'?s?\s*(?:Name)?"))
    owners: list[Owner] = [_owner(readings[g[0]], refs) for g in raw]

    def is_death(g: list[int]) -> bool:
        return guesses[g[0]].kind == PageKind.DEATH_CERTIFICATE

    groups: list[list[int]] = []
    merged: list[Owner] = []
    for g, w in zip(raw, owners):
        # Same person, touching, same kind: one document (its original came before the translation).
        # A parent's NID next to that parent's death certificate stays two documents.
        if (groups and w != "unknown" and merged[-1] == w and groups[-1][-1] + 1 == g[0]
                and is_death(groups[-1]) == is_death(g)
                and readings[groups[-1][-1]].source_file == readings[g[0]].source_file):
            groups[-1] = groups[-1] + g
        else:
            groups.append(g)
            merged.append(w)

    death = [is_death(g) for g in groups]
    missing = [w for w in PEOPLE if w not in merged]
    unknown = [k for k, w in enumerate(merged) if w == "unknown"]
    if len(unknown) == 1 and len(missing) == 1:
        k = unknown[0]
        if not (death[k] and missing[0] == "student"):
            merged[k] = missing[0]

    warnings: list[str] = []
    if len(groups) > 3:
        warnings.append(f"{len(groups)} NID/death documents found - check owners")
    for who in PEOPLE:
        for kind in (False, True):  # a parent may have a NID and a death certificate, but not two of one
            if sum(1 for w, d in zip(merged, death) if w == who and d == kind) > 1:
                warnings.append(f"Two documents claim the {who} - check owners")
    return [NidGroup(g, w, d) for g, w, d in zip(groups, merged, death)], warnings


def group_category(g: NidGroup) -> Category | None:
    if g.owner == "student":
        return Category.STUDENT_NID
    if g.owner == "father":
        return Category.FATHER_DEATH_CERT if g.death else Category.FATHER_NID
    if g.owner == "mother":
        return Category.MOTHER_DEATH_CERT if g.death else Category.MOTHER_NID
    return None
