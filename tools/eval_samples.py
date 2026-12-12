"""Accuracy and speed on the office samples (kept only on this PC, never committed).

Usage: uv run python tools/eval_samples.py IN... [--threads 4] [--dpi 150] [--cache results/ocr-cache.pkl]

Right answers: for a split student folder, each file's name ("5 FATHER NID.pdf"); for a combined
PDF, samples/expected/<stem>.csv (page,category). Prints the spike's summary.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import pickle
import re
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from docsorter.categories import LABELS  # noqa: E402
from docsorter.reader import OcrEngine, read_case  # noqa: E402
from docsorter.sorter import sort_case  # noqa: E402
from docsorter.writer import write_case  # noqa: E402

# Drive file name -> right category (first match wins; order matters). From the spike.
TRUTH = [
    (r"FATHER.*DEATH|DEATH.*FATHER", "Father Death Cert"),
    (r"MOTHER.*DEATH|DEATH.*MOTHER", "Mother Death Cert"),
    (r"FATHER", "Father NID"),
    (r"MOTHER", "Mother NID"),
    (r"PICTURE|PHOTO", "Photo"),
    (r"PASSPORT", "Passport"),
    (r"ID CARD|\bCV\b", "ID Card-CV"),
    (r"NID", "Student NID"),
    (r"BIRTH", "Birth Certificate"),
    (r"FAMILY|FRC|RELATIONSHIP", "Family Cert"),
    (r"PERSONAL STATEMENT|STUDY PLAN|\bSOP\b", "Personal Statement-Study Plan"),
    (r"RECOMMENDATION", "Recommendation Letter"),
    (r"\bECA\b|EXTRA CURRICULAR", "ECA"),
    (r"ACADEMIC|APOSTILLE|TRANSCRIPT|SSC|HSC|DEGREE|MARK", "Academic Cert"),
    (r"BANK|SOLVENCY", "Bank Statement"),
    (r"TRADE|TIN\b|EMPLOY", "Trade Licence"),
    (r"TAX|RETURN|CHALLAN", "Income Tax"),
    (r"IELTS|TOPIK|TOEFL|PTE|CEFR|LANGUAGE", "IELTS-TOPIK"),
    (r"AFFIDAVIT", "Affidavit"),
]


def truth_for(name: str) -> str:
    stem = re.sub(r"^\s*\d+[\s._-]*", "", Path(name).stem).upper()
    return next((cat for rx, cat in TRUTH if re.search(rx, stem)), "Others")


class CachedOcr:
    """OCR results keyed by the page image itself, so rule changes re-run in seconds."""

    def __init__(self, engine, path: Path | None):
        self.engine, self.path = engine, path
        self.cache = pickle.loads(path.read_bytes()) if path and path.exists() else {}

    def __call__(self, rgb: np.ndarray, y_offset: int = 0):
        key = (hashlib.blake2b(rgb.tobytes(), digest_size=16).hexdigest(), y_offset)
        if key not in self.cache:
            self.cache[key] = self.engine(rgb, y_offset)
        return self.cache[key]

    def save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_bytes(pickle.dumps(self.cache))


def expected_for(case: Path) -> dict[int, str] | None:
    f = ROOT / "samples" / "expected" / f"{case.stem}.csv"
    if not f.exists():
        return None
    with f.open(encoding="utf-8") as fh:
        return {int(r["page"]): r["category"] for r in csv.DictReader(fh)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", type=Path)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--cache", type=Path)
    a = ap.parse_args()
    ocr = CachedOcr(OcrEngine(threads=a.threads), a.cache)
    out_dir = ROOT / "results"
    stamp = time.strftime("%Y%m%d-%H%M%S")
    rows: list[dict] = []
    t_all = time.perf_counter()
    for case in a.inputs:
        print(f"\n=== {case.name} ===", flush=True)
        t = time.perf_counter()
        read = read_case(case, ocr, dpi=a.dpi)
        secs = time.perf_counter() - t
        result = sort_case(read, date.today())
        for w in result.warnings:
            print(f"  WARNING: {w}")
        expected = expected_for(case) if not case.is_dir() else None
        made = write_case(result.pages, out_dir / "sorted", case.stem, allow_check=True)
        print(f"  files: {', '.join(sorted(p.name for p in made.iterdir()))}")
        for p in result.pages:
            guess = LABELS[p.category] if p.category else f"CHECK ({p.check.value})"
            truth = truth_for(p.src.source.name) if case.is_dir() else (expected or {}).get(p.index + 1, "")
            rows.append({"case": case.name, "page": p.index + 1, "file": p.src.source.name, "truth": truth,
                         "guess": guess, "lines": p.lines, "s_per_page": round(secs / len(result.pages), 2)})
        if result.test_line:
            print(f"  language test: {result.test_line}")
    ocr.save()
    out_dir.mkdir(exist_ok=True)
    csv_path = out_dir / f"run-{stamp}.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n = len(rows)
    print(f"\n----- SUMMARY ({n} pages, {a.threads} threads, {a.dpi} dpi) -----")
    print(f"total wall time : {time.perf_counter() - t_all:.0f} s (cached OCR is not a speed measure)")
    judged = [r for r in rows if r["truth"]]
    if judged:
        right = sum(r["truth"] == r["guess"] for r in judged)
        print(f"right category  : {right}/{len(judged)} = {100 * right / len(judged):.0f}%")
        misses: dict[tuple[str, str], int] = {}
        for r in judged:
            if r["truth"] != r["guess"]:
                misses[(r["truth"], r["guess"])] = misses.get((r["truth"], r["guess"]), 0) + 1
        for (t, g), k in sorted(misses.items(), key=lambda x: -x[1]):
            print(f"  {k:3d} x  {t:30s} -> {g}")
    print(f"\nper-page details: {csv_path}")


if __name__ == "__main__":
    main()
