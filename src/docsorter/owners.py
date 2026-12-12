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
