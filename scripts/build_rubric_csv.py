"""Build data/rubric.csv from the criteria table in notes/rubric.md (Section 3).

notes/rubric.md is the single source of truth for the rubric wording.
Run from the project root:  python -I scripts/build_rubric_csv.py
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "notes" / "rubric.md"
OUT = ROOT / "data" / "rubric.csv"

COLUMNS = ["id", "side", "group", "aspect", "criterion", "source_trace",
           "level_0", "level_1", "level_2"]
EXPECTED_IDS = [f"R{i}" for i in range(1, 16)]
GROUPS = {
    "A": "Acquisition",
    "B": "Evidence content",
    "C": "Interpretability and integrity",
    "D": "Data lifecycle",
    "E": "Oversight and investigator access",
}


def parse_rows(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        if not re.match(r"^\| R\d+ \|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != len(COLUMNS):
            sys.exit(f"Bad column count ({len(cells)}) in row: {line[:60]}")
        rows.append(dict(zip(COLUMNS, cells)))
    return rows


def main() -> None:
    rows = parse_rows(SRC.read_text(encoding="utf-8"))
    ids = [r["id"] for r in rows]
    if ids != EXPECTED_IDS:
        sys.exit(f"Rubric IDs must be R1-R15 in order, found: {ids}")
    for r in rows:
        if r["side"] not in {"U", "I"}:
            sys.exit(f"{r['id']}: side must be U or I, found {r['side']!r}")
        if r["group"] not in GROUPS:
            sys.exit(f"{r['id']}: unknown group {r['group']!r}")
        r["group_name"] = GROUPS[r["group"]]
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS[:3] + ["group_name"] + COLUMNS[3:])
        w.writeheader()
        w.writerows(rows)
    u = sum(r["side"] == "U" for r in rows)
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(rows)} criteria "
          f"(U={u}, max {2 * u}; I={len(rows) - u}, max {2 * (len(rows) - u)})")


if __name__ == "__main__":
    main()
