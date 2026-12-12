"""Document Sorter.

  DocumentSorter                          open the window
  DocumentSorter sort IN --out DIR        sort without the window (CHECK files written for unplaced pages)
  DocumentSorter bench IN                 measure reading speed only
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date
from pathlib import Path

from .reader import InputError, OcrEngine, read_case
from .sorter import sort_case
from .writer import folder_name, write_case


def _sort(a: argparse.Namespace) -> int:
    case = read_case(Path(a.input), OcrEngine(threads=a.threads), dpi=a.dpi)
    result = sort_case(case, date.today())
    for w in result.warnings:
        print(f"WARNING: {w}")
    name = folder_name(result.student_name or Path(a.input).stem, date.today())
    out = write_case(result.pages, Path(a.out), name, allow_check=True)
    print(f"saved: {out}")
    for f in sorted(out.iterdir(), key=lambda p: (len(p.name.split(" ")[0]), p.name)):
        print(f"  {f.name}")
    return 0


def _bench(a: argparse.Namespace) -> int:
    t = time.perf_counter()
    case = read_case(Path(a.input), OcrEngine(threads=a.threads), dpi=a.dpi)
    total = time.perf_counter() - t
    n = len(case.pages)
    per_page = total / n
    print(f"pages: {n}")
    print(f"seconds per page: {per_page:.2f}")
    print(f"minutes for 30 pages: {30 * per_page / 60:.1f} (target 2.0)")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        from .app import run_window

        run_window()
        return 0
    ap = argparse.ArgumentParser(prog="DocumentSorter")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("sort", "bench"):
        p = sub.add_parser(name)
        p.add_argument("input")
        p.add_argument("--threads", type=int, default=4)
        p.add_argument("--dpi", type=int, default=150)
        if name == "sort":
            p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        return _sort(a) if a.cmd == "sort" else _bench(a)
    except InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
