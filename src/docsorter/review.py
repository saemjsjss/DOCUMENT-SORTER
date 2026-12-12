"""What staff change on the review screen, and whether Save is allowed yet."""

from __future__ import annotations

import io

from PIL import Image

from .categories import Category, CheckReason
from .sorter import PageResult, SortResult


class ReviewState:
    def __init__(self, result: SortResult):
        self.result = result
        self.pages: list[PageResult] = result.pages

    def set_category(self, index: int, cat: Category, whole_group: bool = False) -> None:
        target = self.pages[index]
        group = target.group
        pages = [p for p in self.pages if whole_group and group is not None and p.group == group] or [target]
        for p in pages:
            p.category = cat
            p.check = None
            if not whole_group:
                p.group = None  # moved out of its NID group on its own

    def rotate(self, index: int) -> None:
        """Turn one page a quarter clockwise; the thumbnail turns with it."""
        p = self.pages[index]
        p.rotation = (p.rotation + 90) % 360
        if p.thumb_jpeg:
            img = Image.open(io.BytesIO(p.thumb_jpeg)).rotate(-90, expand=True)
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=80)
            p.thumb_jpeg = buf.getvalue()

    def move_within_file(self, index: int, new_pos: int) -> None:
        moving = self.pages[index]
        same = sorted((p for p in self.pages if p.category is moving.category and p is not moving),
                      key=lambda p: p.order)
        new_pos = max(0, min(new_pos, len(same)))
        slots = sorted(p.order for p in self.pages if p.category is moving.category)
        same.insert(new_pos, moving)
        for p, o in zip(same, slots):
            p.order = o

    def put_remaining_in_others(self) -> int:
        """Only pages the sorter could not place. A NID with no owner still needs its owner picked."""
        n = 0
        for p in self.pages:
            if p.category is None and p.check is CheckReason.NOT_SORTED:
                p.category, p.check = Category.OTHERS, None
                n += 1
        return n

    def files(self) -> list[tuple[Category, int]]:
        counts: dict[Category, int] = {}
        for p in self.pages:
            if p.category is not None:
                counts[p.category] = counts.get(p.category, 0) + 1
        return sorted(counts.items())

    def blockers(self, student_name: str) -> list[str]:
        out = []
        unsorted = sum(1 for p in self.pages if p.category is None and p.check is not CheckReason.OWNER_UNKNOWN)
        no_owner = sum(1 for p in self.pages if p.category is None and p.check is CheckReason.OWNER_UNKNOWN)
        if unsorted:
            out.append(f"{unsorted} pages not sorted")
        if no_owner:
            out.append(f"{no_owner} NID/death pages have no owner")
        if not student_name.strip():
            out.append("Type the student's name")
        return out
