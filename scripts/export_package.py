"""Build the public evidence package of the documentary audit (Phase 8).

Standard library only. Run from the project root:
    python -I scripts/export_package.py [--version 1.0]

Writes dist/aifr-evidence-package-v<version>/ and a .zip of it. Publishing the package
(GitHub, Zenodo) is the author's step; this script only builds and checks it locally.

What goes in: the coding sheets, the document log (URL, access date, SHA-256, Wayback URL),
the rubric, the published observations, the case-source log, the platform selection, the
consistency pass, the derived scores, the figures, and the scripts.
What never goes in: the archived provider documents and their text extracts (copyright stays
with the providers; the log links the Wayback copies instead), the case-source files (news
articles, posts), evidence/ (private), lab/, notes/, sources/, and the unused
human-validation sample.

Checks (the build fails if any check fails):
  1. every coding row: score in 0/1/2; a score of 1 or 2 has a quote and a doc_id that is in
     documents.csv; a score of 0 has a search record; quotes are at most 40 words (80
     characters for Chinese quotes);
  2. every published observation has a page number and a source key; observations are at most
     40 words;
  3. every document has a 64-hex SHA-256 and a Wayback URL;
  4. no file in the package contains an absolute local path or a personal webmail address;
  5. the scores are reproduced: scripts/score.py is run inside the package, and its outputs
     must be byte-identical to the project's own data/scores.csv, criterion_summary.csv,
     scanlon_summary.csv, and sensitivity.txt.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
CUTOFF = "26 November 2026"
REPO_URL = "https://github.com/swardiantara/AIFR"
# Stored byte for byte by git (no CRLF/LF conversion), so SHA256SUMS.txt verifies after a clone.
GITATTRIBUTES = "* -text\n"

DATA_FILES = [
    "data/coding.csv",
    "data/coding_scanlon.csv",
    "data/documents.csv",
    "data/collection_queue.csv",
    "data/rubric.csv",
    "data/platform_selection.csv",
    "data/literature_observations.csv",
    "data/case_sources.csv",
    "data/consistency/blind_input.csv",
    "data/consistency/blind_scores.csv",
    "data/consistency/comparison.csv",
    "data/scores.csv",
    "data/criterion_summary.csv",
    "data/scanlon_summary.csv",
    "data/sensitivity.txt",
]
SCRIPT_FILES = [
    "scripts/archive_doc.py",
    "scripts/search_battery.py",
    "scripts/scanlon_battery.py",
    "scripts/add_coding_rows.py",
    "scripts/build_rubric_csv.py",
    "scripts/build_scanlon_coding.py",
    "scripts/score.py",
    "scripts/figures.py",
    "scripts/rubric_to_tex.py",
    "scripts/platforms_to_tex.py",
    "scripts/render_coding.py",
    "scripts/export_package.py",
]
FIGURE_FILES = [
    "paper/figures/heatmap.pdf",
    "paper/figures/heatmap.png",
    "paper/figures/sides.pdf",
    "paper/figures/sides.png",
    "LICENSE",
]
# Outputs of score.py that must be reproduced byte for byte.
REPRODUCED = ["data/scores.csv", "data/criterion_summary.csv",
              "data/scanlon_summary.csv", "data/sensitivity.txt"]
# Never copied, whatever the lists above say.
FORBIDDEN_PREFIXES = ("sources/", "evidence/", "lab/", "notes/", "data/validation/")

CJK = re.compile(r"[　-〿一-鿿＀-￯]")
ABS_PATH = re.compile(r"\b[A-Za-z]:[\\/][^\s,;\"']|/home/[a-z]|/Users/[A-Za-z]")
WEBMAIL = re.compile(r"[\w.+-]+@(?:gmail|googlemail|outlook|hotmail|yahoo|qq|163|126)\.com", re.I)


def read_csv(rel: str) -> list[dict]:
    with (ROOT / rel).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def quote_too_long(q: str) -> bool:
    q = q.replace("[...]", " ")
    if CJK.search(q):
        return len(CJK.findall(q)) > 80
    return len(q.split()) > 40


def check_data() -> list[str]:
    err: list[str] = []
    docs = {r["doc_id"] for r in read_csv("data/documents.csv")}
    for r in read_csv("data/documents.csv"):
        if not re.fullmatch(r"[0-9a-f]{64}", r["sha256"].strip()):
            err.append(f"documents.csv {r['doc_id']}: bad sha256")
        if not r["wayback_url"].strip():
            err.append(f"documents.csv {r['doc_id']}: no Wayback URL")
    coding = read_csv("data/coding.csv")
    if len(coding) != 270:
        err.append(f"coding.csv: {len(coding)} rows, expected 270 (18 tiers x 15 criteria)")
    for r in coding:
        key = f"coding.csv {r['platform']}/{r['tier']}/{r['criterion']}"
        if r["score"] not in {"0", "1", "2"}:
            err.append(f"{key}: score {r['score']!r}")
            continue
        if r["score"] != "0":
            if not r["quote"].strip():
                err.append(f"{key}: positive score without a quote")
            if r["doc_id"] not in docs:
                err.append(f"{key}: doc_id {r['doc_id']!r} not in documents.csv")
        elif not r["searched"].strip():
            err.append(f"{key}: score 0 without a search record")
        if r["quote"].strip() and quote_too_long(r["quote"]):
            err.append(f"{key}: quote over the length limit")
    for r in read_csv("data/literature_observations.csv"):
        if not r["page"].strip() or not r["source_key"].strip():
            err.append(f"literature_observations.csv {r['id']}: no page or source key")
        if quote_too_long(r["observation"]):
            err.append(f"literature_observations.csv {r['id']}: observation over 40 words")
    return err


def copy_files(out: Path) -> list[str]:
    copied = []
    for rel in DATA_FILES + SCRIPT_FILES + FIGURE_FILES:
        if rel.startswith(FORBIDDEN_PREFIXES):
            sys.exit(f"refused: {rel} is in a private or copyrighted folder")
        src = ROOT / rel
        if not src.is_file():
            sys.exit(f"missing: {rel}")
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(rel)
    (out / "paper" / "tables").mkdir(parents=True, exist_ok=True)  # score.py writes its tables here
    return copied


def scan_privacy(out: Path) -> list[str]:
    err = []
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.suffix in {".csv", ".txt", ".py", ".md", ".tex"}:
            text = p.read_text(encoding="utf-8", errors="replace")
            for rx, what in ((ABS_PATH, "absolute local path"), (WEBMAIL, "personal webmail address")):
                m = rx.search(text)
                if m:
                    err.append(f"{p.relative_to(out).as_posix()}: {what}: {m.group(0)[:40]!r}")
    return err


def reproduce(out: Path) -> list[str]:
    run = subprocess.run([sys.executable, "-I", str(out / "scripts" / "score.py")],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if run.returncode != 0:
        return [f"score.py failed inside the package:\n{run.stderr[-800:]}"]
    return [f"{rel}: not reproduced by score.py" for rel in REPRODUCED
            if (out / rel).read_bytes() != (ROOT / rel).read_bytes()]


def readme(version: str) -> str:
    docs = read_csv("data/documents.csv")
    coding = read_csv("data/coding.csv")
    obs = read_csv("data/literature_observations.csv")
    cases = read_csv("data/case_sources.csv")
    tiers = {(r["platform"], r["tier"]) for r in coding}
    quoted = sum(1 for r in coding if r["quote"].strip())
    no_wb = [r["doc_id"] for r in cases if not r["wayback_url"].strip()]
    return f"""# AIFR evidence package, version {version}

Evidence package of the paper *Measuring the Forensic Readiness of Generative AI Platforms:
A Rubric and a Documentary Audit of 12 Platforms*.

Repository: {REPO_URL}

The package contains the data needed to check every score of the documentary audit against
its source, and the scripts that produced the derived results. Coding cut-off date: {CUTOFF}.
All scores describe the public documentation in force on that date, i.e., **stated readiness**.
A score of 0 means "not documented in the archived documents after the recorded search",
not necessarily "not implemented".

## Contents

| Path | Content |
|---|---|
| `data/rubric.csv` | The AIFR-Rubric: 15 criteria, user or investigator side, source trace, and the level descriptions 0/1/2 used for coding (Appendix A of the paper) |
| `data/coding.csv` | {len(coding)} coding rows ({len(tiers)} tiers x 15 criteria): score, verbatim quote, document, location, rationale, search record, documented exclusions; {quoted} rows carry a quote |
| `data/coding_scanlon.csv` | Supplementary check against the minimum AI interaction record of Scanlon (2026) |
| `data/documents.csv` | {len(docs)} archived documents: URL, title, access date, SHA-256, Wayback URL, language |
| `data/collection_queue.csv` | The collection plan from which the documents were archived |
| `data/platform_selection.csv` | Screening of the ranked products against the inclusion criteria, with the IC2 quotes |
| `data/consistency/` | Blind consistency pass: input (quotes without scores), blind scores, and comparison |
| `data/literature_observations.csv` | {len(obs)} previously reported observations of provider-released data, each with source and page, and its relation to the stated score |
| `data/case_sources.csv` | Sources of the motivating cases, with SHA-256 |
| `data/scores.csv`, `criterion_summary.csv`, `scanlon_summary.csv`, `sensitivity.txt` | Derived results (index, subtotals, user and investigator sides, sensitivity analysis) |
| `scripts/` | Archiving, search, coding-check, scoring, figure, and table scripts, and this export script |
| `paper/figures/` | The figures of Section 6 |
| `SHA256SUMS.txt` | SHA-256 of every file in the package; check with `sha256sum -c SHA256SUMS.txt` |
| `LICENSE` | Apache License 2.0 |
| `.gitattributes` | Keeps git from changing line endings, so that the checksums hold after a clone |

## The archived documents are not redistributed

The copyright of the provider documents remains with the providers. Each document is
identified in `data/documents.csv` by its URL, access date, and Wayback Machine snapshot.
The SHA-256 is that of the file as saved on the access date. A Wayback copy is served with
archive markup, so its bytes differ, but its text can be used to check the quotes. Every
quote is verbatim and at most 40 words (80 characters for Chinese quotes); fragments of one
document are joined with `[...]`.
The files of the motivating cases are not redistributed either. Their URLs and hashes are in
`data/case_sources.csv`; {len(no_wb)} of the {len(cases)} sources have no Wayback snapshot
({", ".join(no_wb) if no_wb else "none"}).

## Reproducing the results

Python 3.10 or later, standard library only:

    python -I scripts/score.py

regenerates `data/scores.csv`, `criterion_summary.csv`, `scanlon_summary.csv`,
`sensitivity.txt`, and the LaTeX tables in `paper/tables/`. The export script checked that the
first four are byte-identical to the versions reported in the paper. `scripts/figures.py`
needs matplotlib. The archiving and search scripts need the archived documents, which are not
included; they document how the collection and the keyword search were carried out.

## Use of an AI assistant

The coding rows and the scripts were drafted by an AI coding assistant (Claude Code, developed
by Anthropic), and every row was approved by the author. As Anthropic operates one of the
audited platforms, the measures taken to keep the audit neutral are described in the paper
(Sections 5.6 and 9). The quotes and the search records are released to allow anyone to
re-examine the coding.

## License and citation

The data and the scripts are released under the Apache License 2.0 (`LICENSE`). The quotes
in the coding sheets remain the text of the providers and are included as short verbatim
excerpts for verification only.

Citation: please cite the paper (arXiv identifier to be added after posting).
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--version", default="1.0")
    args = ap.parse_args()
    name = f"aifr-evidence-package-v{args.version}"
    out = DIST / name

    errors = check_data()
    if errors:
        sys.exit("data checks failed:\n  " + "\n  ".join(errors))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    copied = copy_files(out)
    (out / "README.md").write_text(readme(args.version), encoding="utf-8", newline="\n")
    (out / ".gitattributes").write_bytes(GITATTRIBUTES.encode("ascii"))
    errors = reproduce(out) + scan_privacy(out)
    if errors:
        sys.exit("package checks failed:\n  " + "\n  ".join(errors))
    # score.py also wrote its LaTeX tables into the package; keep them, then hash everything.
    files = sorted(p for p in out.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}" for p in files]
    # LF line endings on every OS: `sha256sum -c` cannot read CRLF lines.
    (out / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    for d in out.rglob("__pycache__"):
        shutil.rmtree(d)
    zpath = DIST / f"{name}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob("*")):
            if p.is_file():
                z.write(p, f"{name}/{p.relative_to(out).as_posix()}")
    print(f"{len(copied)} files copied, checks passed, {len(files) + 1} files in the package")
    print(f"wrote {out.relative_to(ROOT).as_posix()}/ and {zpath.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
