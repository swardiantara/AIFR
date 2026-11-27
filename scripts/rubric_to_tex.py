"""Generate LaTeX tables of the AIFR-Rubric from data/rubric.csv (no hand transcription).

Writes paper/tables/rubric_criteria.tex (ID, side, group, aspect, criterion, source trace)
and paper/tables/rubric_levels.tex (level descriptions 0/1/2, for Appendix A).
Run from the project root: python -I scripts/rubric_to_tex.py
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "paper" / "tables"

# Source keys in rubric.csv -> citation keys in refs.bib
CITE = {"S1": r"\citep{gdpr2016}", "S2": r"\citep{acpo2012}", "S3": r"\citep{coe2001budapest}",
        "S4": r"\citep{kent2006nist}", "S5": r"\citep{iso27037}", "S6": r"\citep{iso27042}",
        "S7": r"\citep{iso27043}", "S8": r"\citep{iso20889}"}


def esc(s: str) -> str:
    s = s.replace("\\", r"\textbackslash{}")
    for a, b in [("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_"), ("$", r"\$")]:
        s = s.replace(a, b)
    s = s.replace("**", "")
    s = re.sub(r'"([^"]+)"', r"``\1''", s)
    return s


def trace(s: str) -> str:
    s = re.sub(r"\s*\[(changed|verify)[^\]]*\]", "", s)  # internal markers are not printed
    parts = []
    for p in s.split(";"):
        p = p.strip()
        m = re.match(r"(S\d)\s+(.*)", p)
        if m and m.group(1) == "S1":  # GDPR is cited by its alias (D21): (GDPR, Art. 15(3))
            where = esc(m.group(2).removeprefix("GDPR").strip()).replace(". ", ".~")
            parts.append(rf"\citepalias[{where}]{{gdpr2016}}")
        elif m:
            name = esc(m.group(2))
            parts.append(f"{name} {CITE[m.group(1)]}")
        elif p:
            parts.append(esc(p))
    return "; ".join(parts)


def main() -> None:
    rows = list(csv.DictReader((ROOT / "data/rubric.csv").open(encoding="utf-8")))
    OUT.mkdir(parents=True, exist_ok=True)
    side = {"U": "U", "I": "I"}
    crit = [r"\begin{table*}[!tbp]", r"\centering", r"\footnotesize",
            r"\caption{The AIFR-Rubric criteria. Side: U = user-side evidence, I = investigator access. "
            r"Groups: A acquisition, B evidence content, C interpretability and integrity, D data life cycle, "
            r"E oversight and investigator access. Level descriptions are given in Appendix~\ref{app:levels}.}",
            r"\label{tab:rubric}",
            r"\begin{tabularx}{\textwidth}{@{}l c c L{2.4cm} X L{4.6cm}@{}}", r"\toprule",
            r"ID & Side & Group & Aspect & Criterion (what the provider documents) & Source trace \\", r"\midrule"]
    for r in rows:
        crit.append(f"{r['id']} & {side[r['side']]} & {r['group']} & {esc(r['aspect'])} & "
                    f"{esc(r['criterion'])} & {trace(r['source_trace'])} \\\\")
    crit += [r"\bottomrule", r"\end{tabularx}", r"\end{table*}"]
    (OUT / "rubric_criteria.tex").write_text("\n".join(crit) + "\n", encoding="utf-8")

    # table* instead of longtable: the paper is set in two-column mode (D20), where longtable fails.
    lev = [r"\begin{table*}[!tbp]", r"\centering", r"\scriptsize",
           r"\caption{Level descriptions of the AIFR-Rubric. A level is awarded only when every part of its description is met.}",
           r"\label{tab:levels}",
           r"\begin{tabularx}{\textwidth}{@{}l X X X@{}}",
           r"\toprule", r"ID & Level 0 & Level 1 & Level 2 \\", r"\midrule"]
    for r in rows:
        lev.append(f"{r['id']} & {esc(r['level_0'])} & {esc(r['level_1'])} & {esc(r['level_2'])} \\\\[2pt]")
    lev += [r"\bottomrule", r"\end{tabularx}", r"\end{table*}"]
    (OUT / "rubric_levels.tex").write_text("\n".join(lev) + "\n", encoding="utf-8")
    print("wrote paper/tables/rubric_criteria.tex and rubric_levels.tex")


if __name__ == "__main__":
    main()
