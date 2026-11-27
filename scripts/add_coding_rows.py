"""Append coding rows to data/coding.csv after verifying every quote.

Input: a JSON list of row objects (keys = coding.csv columns). A quote may join
fragments with " [...] "; each fragment must appear verbatim (whitespace-normalized)
in the text extract of its doc_id. Quotes are limited to 40 words (fragments summed).
Rows whose (platform, tier, criterion) already exist are refused, never overwritten.

usage: python -I scripts/add_coding_rows.py rows.json
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODING = ROOT / "data" / "coding.csv"
DOCS = ROOT / "data" / "documents.csv"
COLS = ["platform", "tier", "criterion", "score", "quote", "doc_id", "location",
        "rationale", "searched", "text_version", "documented_exclusions"]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rows = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    docs = {d["doc_id"]: d for d in csv.DictReader(DOCS.open(encoding="utf-8"))}
    existing = {(r["platform"], r["tier"], r["criterion"])
                for r in csv.DictReader(CODING.open(encoding="utf-8"))}
    errors = []
    for r in rows:
        key = (r["platform"], r["tier"], r["criterion"])
        if key in existing:
            errors.append(f"{key}: already coded")
        if str(r["score"]) not in {"0", "1", "2"}:
            errors.append(f"{key}: bad score {r['score']}")
        if r["quote"]:
            d = docs.get(r["doc_id"])
            if not d:
                errors.append(f"{key}: unknown doc_id {r['doc_id']}")
                continue
            text = norm((ROOT / (d["local_path"] + ".txt")).read_text(encoding="utf-8"))
            frags = [norm(f) for f in r["quote"].split("[...]")]
            for f in frags:
                if f and f not in text:
                    errors.append(f"{key}: quote fragment not found in {r['doc_id']}: {f[:70]}")
            words = sum(len(f.split()) for f in frags)
            cjk = sum(len(re.findall(r"[　-〿一-鿿＀-￯]", f)) for f in frags)
            if cjk:  # Chinese has no spaces: 40 words is taken as at most 80 Chinese characters
                if cjk > 80:
                    errors.append(f"{key}: Chinese quote has {cjk} characters (max 80)")
            elif words > 40:
                errors.append(f"{key}: quote has {words} words (max 40)")
        elif str(r["score"]) != "0" or not r.get("searched"):
            errors.append(f"{key}: no quote, so score must be 0 and 'searched' must be filled")
    if errors:
        print("REFUSED, nothing written:\n  " + "\n  ".join(errors))
        sys.exit(1)
    with CODING.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    print(f"OK: {len(rows)} rows appended to {CODING.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
