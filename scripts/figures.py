"""Figures for Section 6, from data/scores.csv (run scripts/score.py first).

  paper/figures/heatmap.pdf   tiers x criteria, levels 0/1/2 (ordinal single-hue ramp + printed level)
  paper/figures/sides.pdf     user-side vs investigator-side subtotal, % of maximum, per tier

Needs matplotlib (user site-packages), so run without -I from the project root:
  python scripts/figures.py
Palette: dataviz reference palette; ordinal blue ramp validated (steps 250/550), categorical slots
1-2 (blue/orange) validated; orange is below 3:1 on white, so markers also differ in shape.
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "paper" / "figures"
CRIT = [f"R{i}" for i in range(1, 16)]
INK, INK2, GRID, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
LEVELS = ["#efefef", "#84b9f3", "#1b64be"]  # 0 neutral, 1 step 250, 2 step 550
BLUE, ORANGE = "#257de0", "#f47230"

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 8, "axes.edgecolor": BASE, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "pdf.fonttype": 42})


def load():
    rows = list(csv.DictReader((ROOT / "data/scores.csv").open(encoding="utf-8")))
    for r in rows:
        for k in CRIT + ["index", "user", "inv"]:
            r[k] = int(r[k])
        r["user_pct"], r["inv_pct"] = float(r["user_pct"]), float(r["inv_pct"])
    return rows  # already ordered: consumer first-party, consumer third-party, enterprise


def blocks(rows):
    """Indices where the row block changes (for separators)."""
    key = [(r["tier"], r["group"] if r["tier"] == "consumer" else "") for r in rows]
    return [i for i in range(1, len(rows)) if key[i] != key[i - 1]]


def heatmap(rows):
    fig, ax = plt.subplots(figsize=(5.5, 4.6))
    data = [[r[c] for c in CRIT] for r in rows]
    ax.imshow(data, cmap=ListedColormap(LEVELS), vmin=-0.5, vmax=2.5, aspect="auto")
    for i, row in enumerate(data):
        for j, v in enumerate(row):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=7,
                    color="#ffffff" if v == 2 else INK)
    # 2px surface gaps between cells
    ax.set_xticks([x - 0.5 for x in range(1, 15)], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(rows))], minor=True)
    ax.grid(which="minor", color="#ffffff", linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    for b in blocks(rows):
        ax.axhline(b - 0.5, color=INK, linewidth=0.8)
    for g in (2, 6, 8, 12):  # group boundaries A|B|C|D|E
        ax.axvline(g - 0.5, color=INK, linewidth=0.8)
    ax.set_xticks(range(15), CRIT)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(rows)), [f"{r['label']}  ({r['index']})" for r in rows])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    for x, g in zip((0.5, 3.5, 6.5, 9.5, 13), "ABCDE"):
        ax.text(x, len(rows) - 0.1, g, ha="center", va="top", fontsize=8, color=INK2)
    side = ["U"] * 8 + ["I", "I", "U", "I", "U", "I", "I"]
    for j, s in enumerate(side):
        ax.text(j, len(rows) + 0.55, s, ha="center", va="top", fontsize=7, color=INK2)
    ax.set_ylim(len(rows) + 0.9, -0.5)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in LEVELS]
    ax.legend(handles, ["0 not documented", "1", "2"], ncol=3, frameon=False, fontsize=7,
              loc="upper center", bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout()
    fig.savefig(OUT / "heatmap.pdf", bbox_inches="tight")
    fig.savefig(OUT / "heatmap.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def sides(rows):
    fig, ax = plt.subplots(figsize=(4.1, 4.2))
    n = len(rows)
    for i, r in enumerate(rows):
        ax.plot([r["user_pct"], r["inv_pct"]], [i, i], color=BASE, linewidth=1.5, zorder=1)
    # equal values would hide one marker: nudge the pair apart vertically
    dy = [0.18 if r["user_pct"] == r["inv_pct"] else 0 for r in rows]
    ax.scatter([r["user_pct"] for r in rows], [i - d for i, d in enumerate(dy)], s=28, color=BLUE, marker="o",
               edgecolor="#ffffff", linewidth=1, zorder=2, label="User side (% of 20)")
    ax.scatter([r["inv_pct"] for r in rows], [i + d for i, d in enumerate(dy)], s=28, color=ORANGE, marker="s",
               edgecolor="#ffffff", linewidth=1, zorder=2, label="Investigator side (% of 10)")
    for b in blocks(rows):
        ax.axhline(b - 0.5, color=INK2, linewidth=0.5, linestyle=":")
    ax.set_yticks(range(n), [r["label"] for r in rows])
    ax.set_ylim(n - 0.5, -0.5)
    ax.set_xlim(-3, 103)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.xaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.set_xlabel("Subtotal, % of maximum")
    ax.tick_params(length=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.4, -0.1), ncol=1)
    fig.tight_layout()
    fig.savefig(OUT / "sides.pdf", bbox_inches="tight")
    fig.savefig(OUT / "sides.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = load()
    heatmap(rows)
    sides(rows)
    print("wrote paper/figures/heatmap.pdf and sides.pdf")


if __name__ == "__main__":
    main()
