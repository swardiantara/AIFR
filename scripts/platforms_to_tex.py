"""Generate the platform table of Section 5 from the project data (no hand transcription).

Inputs: data/platform_selection.csv (ranks, group), data/documents.csv (archived documents),
data/coding.csv (which tiers were coded, and the language of the coded documents).
Output: paper/tables/platforms.tex
Run from the project root: python -I scripts/platforms_to_tex.py
"""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# product name in platform_selection.csv -> platform id in documents.csv / coding.csv
IDS = {"ChatGPT": "chatgpt", "Gemini": "gemini", "Claude": "claude", "DeepSeek": "deepseek",
       "Grok": "grok", "Doubao": "doubao", "Meta AI": "metaai", "Kimi": "kimi", "Qwen": "qwen",
       "Microsoft Copilot": "copilot", "Perplexity": "perplexity", "Dola": "dola"}


def read(name):
    return list(csv.DictReader((ROOT / "data" / name).open(encoding="utf-8")))


def main() -> None:
    sel = [r for r in read("platform_selection.csv") if r["group"] != "excluded"]
    docs = read("documents.csv")
    coding = read("coding.csv")
    ndocs = Counter(r["platform"] for r in docs)
    ent = {r["platform"] for r in coding if r["tier"] == "enterprise"}
    coded_docs = {r["doc_id"] for r in coding if r["doc_id"].strip()}
    lang = {}
    for r in docs:
        if r["doc_id"] in coded_docs:
            lang.setdefault(r["platform"], set()).add(r["language"])

    groups = [("first-party", "First-party model"),
              ("third-party or undisclosed model", "Third-party or undisclosed model")]
    out = [r"\begin{table}[!tbp]", r"\centering", r"\footnotesize",
           r"\caption{Audited platforms. Ranks are taken from the web list (Similarweb, unique monthly "
           r"visits) and the mobile list (Sensor Tower, monthly active users) of \citet{moore2026a16z}, "
           r"both for August 2026; -- means not in the top 50. Ent.: a separate enterprise row is scored "
           r"(documentation only). Docs: documents archived for the platform, both tiers. "
           r"Lang.: language of the coded documents.}",
           r"\label{tab:platforms}",
           r"\begin{tabular}{@{}lccccc@{}}", r"\toprule",
           r"Platform & Web & Mobile & Ent. & Docs & Lang. \\", r"\midrule"]
    for key, label in groups:
        rows = [r for r in sel if r["group"] == key]
        rows.sort(key=lambda r: min(int(r["web_rank"] or 99), int(r["mobile_rank"] or 99)))
        out.append(rf"\multicolumn{{6}}{{@{{}}l}}{{\textit{{{label} ({len(rows)})}}}} \\")
        for r in rows:
            pid = IDS[r["product"]]
            out.append(f"{r['product']} & {r['web_rank'] or '--'} & {r['mobile_rank'] or '--'} & "
                       f"{'yes' if pid in ent else 'no'} & {ndocs[pid]} & "
                       f"{', '.join(sorted(lang.get(pid, {'--'})))} \\\\")
    out += [r"\midrule",
            rf"Total & & & {len(ent)} & {sum(ndocs.values())} & \\",
            r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (ROOT / "paper" / "tables" / "platforms.tex").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("wrote paper/tables/platforms.tex")


if __name__ == "__main__":
    main()
