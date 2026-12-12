"""Turn a spike run CSV into expected answers for combined scans: samples/expected/<case stem>.csv.

Usage: uv run python tools/make_expected.py <spike run CSV>
The expected files hold student data indirectly (page categories only) and stay in samples/ (gitignored).
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(spike_csv: str) -> None:
    rows = defaultdict(list)
    with open(spike_csv, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            rows[r["case"]].append((int(r["page"]), r["guess"]))
    out_dir = ROOT / "samples" / "expected"
    out_dir.mkdir(parents=True, exist_ok=True)
    for case, pages in rows.items():
        path = out_dir / f"{Path(case).stem}.csv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["page", "category"])
            w.writerows(sorted(pages))
        print(f"{path.name}: {len(pages)} rows")


if __name__ == "__main__":
    main(sys.argv[1])
