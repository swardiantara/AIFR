"""Compute the AIFR-Rubric indices from data/coding.csv (CLAUDE.md Section 6).

Outputs
  data/scores.csv                 one line per tier: R1..R15, groups A-E, user/investigator subtotals
                                  (raw and % of maximum), index, weighted index, R1=0 flag
  data/criterion_summary.csv      per criterion: count of 0/1/2 over all 18 rows and per tier
  data/sensitivity.txt            Kendall's tau-b (equal vs integrity-weighted) and rank changes
  data/scanlon_summary.csv        supplementary check: DO/DR/ND counts per element
  paper/tables/scores.tex         results table (index, groups, sides) for Section 6
  paper/tables/scanlon.tex        supplementary-check table for Section 6
Run from the project root: python -I scripts/score.py
"""
import csv
from collections import Counter
from pathlib import Path

import math


def kendalltau(x, y):
    """Kendall's tau-b (handles ties); standard library only, as the scripts run with python -I."""
    nc = nd = tx = ty = 0
    n = len(x)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = x[i] - x[j], y[i] - y[j]
            if a == 0 and b == 0:
                continue
            if a == 0:
                tx += 1
            elif b == 0:
                ty += 1
            elif (a > 0) == (b > 0):
                nc += 1
            else:
                nd += 1
    den = math.sqrt((nc + nd + tx) * (nc + nd + ty))
    return (nc - nd) / den if den else float("nan")


ROOT = Path(__file__).resolve().parent.parent
CRIT = [f"R{i}" for i in range(1, 16)]
GROUPS = {"A": ["R1", "R2"], "B": ["R3", "R4", "R5", "R6"], "C": ["R7", "R8"],
          "D": ["R9", "R10", "R11", "R12"], "E": ["R13", "R14", "R15"]}
USER = ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R11", "R13"]
INV = ["R9", "R10", "R12", "R14", "R15"]
DOUBLE = CRIT[:8]  # sensitivity: R1-R8 counted double (max 46)

NAMES = {"chatgpt": "ChatGPT", "gemini": "Gemini", "claude": "Claude", "deepseek": "DeepSeek",
         "grok": "Grok", "doubao": "Doubao", "metaai": "Meta AI", "kimi": "Kimi", "qwen": "Qwen",
         "copilot": "Microsoft Copilot", "perplexity": "Perplexity", "dola": "Dola"}
THIRD = {"copilot", "perplexity", "dola"}  # third-party or undisclosed model group (D12)


def label(p, t):
    return NAMES[p] + (" Ent." if t == "enterprise" else "") + ("$^{*}$" if p in THIRD else "")


def plain(p, t):
    return NAMES[p] + (" Ent." if t == "enterprise" else "") + ("*" if p in THIRD else "")


def load():
    rows = list(csv.DictReader((ROOT / "data/coding.csv").open(encoding="utf-8")))
    tiers = {}
    for r in rows:
        tiers.setdefault((r["platform"], r["tier"]), {})[r["criterion"]] = int(r["score"])
    for k, v in tiers.items():
        assert sorted(v) == sorted(CRIT), f"{k} incomplete: {sorted(v)}"
    return tiers


def compute(tiers):
    out = []
    for (p, t), s in tiers.items():
        d = {"platform": p, "tier": t, "label": plain(p, t),
             "group": "third-party" if p in THIRD else "first-party", **{c: s[c] for c in CRIT}}
        for g, cs in GROUPS.items():
            d[g] = sum(s[c] for c in cs)
        d["user"] = sum(s[c] for c in USER)
        d["inv"] = sum(s[c] for c in INV)
        d["user_pct"] = round(100 * d["user"] / (2 * len(USER)), 1)
        d["inv_pct"] = round(100 * d["inv"] / (2 * len(INV)), 1)
        d["index"] = sum(s.values())
        d["weighted"] = d["index"] + sum(s[c] for c in DOUBLE)
        d["r1_zero"] = int(s["R1"] == 0)
        out.append(d)
    out.sort(key=lambda d: (d["tier"] != "consumer", d["group"] != "first-party", -d["index"], d["label"]))
    return out


def ranks(values):
    """Competition ranks (1 = highest), ties share the best rank."""
    return [1 + sum(v2 > v for v2 in values) for v in values]


def sensitivity(scores):
    lines = []
    cells = [("all 18 rows", scores)]
    for tier in ("consumer", "enterprise"):
        for grp in ("first-party", "third-party"):
            sub = [d for d in scores if d["tier"] == tier and d["group"] == grp]
            if len(sub) >= 3:
                cells.append((f"{tier}, {grp} ({len(sub)} rows)", sub))
    cells.append(("enterprise rows (6)", [d for d in scores if d["tier"] == "enterprise"]))
    for name, sub in cells:
        a = [d["index"] for d in sub]
        b = [d["weighted"] for d in sub]
        tau = kendalltau(a, b)
        ra, rb = ranks(a), ranks(b)
        moved = [f"{d['label']} {x}->{y}" for d, x, y in zip(sub, ra, rb) if x != y]
        lines.append(f"{name}: tau-b = {tau:.3f}; rank changes: {', '.join(moved) or 'none'}")
    return "\n".join(lines)


def criterion_summary(scores):
    out = []
    for c in CRIT:
        row = {"criterion": c}
        for tier in ("all", "consumer", "enterprise"):
            sub = [d for d in scores if tier == "all" or d["tier"] == tier]
            cnt = Counter(d[c] for d in sub)
            for lvl in (0, 1, 2):
                row[f"{tier}_{lvl}"] = cnt.get(lvl, 0)
        out.append(row)
    return out


def scanlon():
    rows = list(csv.DictReader((ROOT / "data/coding_scanlon.csv").open(encoding="utf-8")))
    els = ["E1", "E5", "E6", "E8", "E12", "E13h"]
    out = []
    for e in els:
        cnt = Counter(r["level"] for r in rows if r["element"] == e)
        out.append({"element": e, "DO": cnt.get("DO", 0), "DR": cnt.get("DR", 0), "ND": cnt.get("ND", 0),
                    "DO_rows": "; ".join(plain(r["platform"], r["tier"]) for r in rows
                                         if r["element"] == e and r["level"] == "DO"),
                    "DR_rows": "; ".join(plain(r["platform"], r["tier"]) for r in rows
                                         if r["element"] == e and r["level"] == "DR")})
    return out


def write_csv(path, rows):
    with (ROOT / path).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def scores_tex(scores):
    t = [r"\begin{table*}[!tbp]", r"\centering", r"\footnotesize",
         r"\caption{Stated-readiness scores. Index: unweighted sum (0--30). Groups: A acquisition (max 4), "
         r"B evidence content (8), C interpretability and integrity (4), D data life cycle (8), "
         r"E oversight and investigator access (6). User: user-side subtotal (max 20); Inv.: "
         r"investigator-side subtotal (max 10), each also as a percentage of its maximum. Weighted: "
         r"R1--R8 counted double (max 46). $^{*}$Third-party or undisclosed model group, ranked separately. "
         r"Enterprise (Ent.) rows are scored from documentation only.}",
         r"\label{tab:scores}",
         r"\begin{tabular}{@{}lccccccccccc@{}}", r"\toprule",
         r"Tier & Index & A & B & C & D & E & User & User \% & Inv. & Inv. \% & Weighted \\", r"\midrule"]
    blocks = [("consumer", "first-party", "Consumer tiers, first-party model"),
              ("consumer", "third-party", "Consumer tiers, third-party or undisclosed model"),
              ("enterprise", None, "Enterprise tiers (documentation only)")]
    for tier, grp, title in blocks:
        sub = [d for d in scores if d["tier"] == tier and (grp is None or d["group"] == grp)]
        t.append(rf"\multicolumn{{12}}{{@{{}}l}}{{\textit{{{title}}}}} \\")
        for d in sub:
            t.append(f"{label(d['platform'], d['tier'])} & {d['index']} & {d['A']} & {d['B']} & {d['C']} & "
                     f"{d['D']} & {d['E']} & {d['user']} & {d['user_pct']:.0f} & {d['inv']} & "
                     f"{d['inv_pct']:.0f} & {d['weighted']} \\\\")
    t += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    (ROOT / "paper/tables/scores.tex").write_text("\n".join(t) + "\n", encoding="utf-8")


def scanlon_tex(sc):
    names = {"E1": "Stable interaction identifier", "E5": "Model parameters and configuration",
             "E6": "System and developer instruction identifiers", "E8": "Moderation and safety-layer events",
             "E12": "Human approval, override, or escalation events",
             "E13h": "Retention, deletion, export, and disclosure history (per user)"}
    t = [r"\begin{table}[!tbp]", r"\centering", r"\footnotesize",
         r"\caption{Supplementary check against the elements of the minimum AI interaction record "
         r"\citep{scanlon2026investigation} that the rubric does not score, over all 18 rows. DO: documented as "
         r"recorded and obtainable by the user or organization; DR: documented as recorded by the provider only; "
         r"ND: not documented. Not part of the index.}",
         r"\label{tab:scanlon}",
         r"\begin{tabularx}{\columnwidth}{@{}l X ccc@{}}", r"\toprule",
         r"\# & Element & DO & DR & ND \\", r"\midrule"]
    for s in sc:
        e = s["element"].replace("E13h", "E13")
        t.append(f"{e} & {names[s['element']]} & {s['DO']} & {s['DR']} & {s['ND']} \\\\")
    t += [r"\bottomrule", r"\end{tabularx}", r"\end{table}"]
    (ROOT / "paper/tables/scanlon.tex").write_text("\n".join(t) + "\n", encoding="utf-8")


def main():
    scores = compute(load())
    write_csv("data/scores.csv", scores)
    write_csv("data/criterion_summary.csv", criterion_summary(scores))
    sens = sensitivity(scores)
    (ROOT / "data/sensitivity.txt").write_text(sens + "\n", encoding="utf-8")
    sc = scanlon()
    write_csv("data/scanlon_summary.csv", sc)
    scores_tex(scores)
    scanlon_tex(sc)
    for d in scores:
        print(f"{d['label']:<22} idx {d['index']:>2}  A{d['A']} B{d['B']} C{d['C']} D{d['D']} E{d['E']}  "
              f"U {d['user']:>2} ({d['user_pct']:>4}%)  I {d['inv']:>2} ({d['inv_pct']:>4}%)  W {d['weighted']}")
    print(sens)


if __name__ == "__main__":
    main()
