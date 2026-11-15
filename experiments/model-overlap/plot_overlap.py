#!/usr/bin/env python3
"""Dark-theme chart of the overlap results for the showcase deck (and a light version for the README)."""
import json
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = Path(__file__).resolve().parent / "results"
load = lambda t: json.loads((R / f"overlap_{t}.json").read_text())
rows = [("Same AI, split in two", load("chatgpt_vs_split_lsa100")),
        ("ChatGPT vs Claude", load("chatgpt_vs_claude_lsa100")),
        ("…vs Claude’s notes only", load("chatgpt_vs_claude_docs_lsa100"))]
THEMES = {"dark": dict(bg="#18213A", ink="#F3F1EA", ink2="#B8C2D3", grid="#2C3856", null="#8994A8", a="#6FB7E8", b="#F2A65A"),
          "light": dict(bg="#FCFCFB", ink="#0B0B0B", ink2="#52514E", grid="#E4E3DF", null="#8A8A85", a="#2A78D6", b="#EB6834")}


def pct(r, key, base):
    d = r["added_ground_vendi"][key]; b = r["vendi_same_author_union"][base]["mean"]
    return 100 * d["mean"] / b, 100 * d["lo"] / b, 100 * d["hi"] / b


for mode, t in THEMES.items():
    plt.rcParams.update({"font.family": ["DejaVu Sans"], "font.size": 14})
    fig, axes = plt.subplots(1, 3, figsize=(16.64, 3.0), dpi=200, sharey=True, gridspec_kw={"wspace": 0.16})
    fig.patch.set_facecolor(t["bg"])
    ys = [2, 1, 0]
    for ax in axes:
        ax.set_facecolor(t["bg"]); ax.tick_params(colors=t["ink2"], length=0)
        for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(t["grid"]); ax.grid(True, axis="x", color=t["grid"], lw=0.8); ax.set_axisbelow(True)
    axes[0].set_yticks(ys); axes[0].set_yticklabels([r[0] for r in rows], color=t["ink"])
    cols = [t["null"], t["a"], t["a"]]
    # panel 1: AUC
    ax = axes[0]
    for y, (_, r), c in zip(ys, rows, cols):
        m = r["author_auc"]; ax.barh(y, m["mean"] - 0.4, left=0.4, height=0.55, color=c)
        ax.errorbar(m["mean"], y, xerr=[[m["mean"] - m["lo"]], [m["hi"] - m["mean"]]], color=t["ink"], capsize=4, lw=1.5)
        ax.text(m["hi"] + 0.015, y, f"{m['mean']:.2f}", va="center", color=t["ink"], fontsize=14)
    ax.axvline(0.5, color=t["ink2"], ls="--", lw=1.2); ax.set_xlim(0.4, 1.0)
    ax.text(0.505, -0.55, "chance", color=t["ink2"], fontsize=12)
    ax.set_title("Can a classifier tell who wrote it? (AUC)", color=t["ink"], fontsize=14, loc="left")
    # panel 2: MST mixing
    ax = axes[1]
    for y, (_, r), c in zip(ys, rows, cols):
        m = r["mst_mixing_ratio"]; ax.barh(y, m["mean"], height=0.55, color=c)
        ax.errorbar(m["mean"], y, xerr=[[m["mean"] - m["lo"]], [m["hi"] - m["mean"]]], color=t["ink"], capsize=4, lw=1.5)
        ax.text(m["hi"] + 0.02, y, f"{m['mean']:.2f}", va="center", color=t["ink"], fontsize=14)
    ax.axvline(1.0, color=t["ink2"], ls="--", lw=1.2); ax.set_xlim(0, 1.25)
    ax.text(1.005, -0.55, "fully mixed", color=t["ink2"], fontsize=12)
    ax.set_title("How mixed are their neighbourhoods?", color=t["ink"], fontsize=14, loc="left")
    # panel 3: added ground
    ax = axes[2]
    for y, (_, r) in zip(ys, rows):
        for dy, key, base, c in ((0.16, "claude_adds_to_chatgpt", "a", t["a"]), (-0.16, "chatgpt_adds_to_claude", "b", t["b"])):
            m, lo, hi = pct(r, key, base)
            ax.barh(y + dy, m, height=0.3, color=t["null"] if y == 2 else c)
            ax.errorbar(m, y + dy, xerr=[[m - lo], [hi - m]], color=t["ink"], capsize=3, lw=1.2)
    ax.axvline(0, color=t["ink2"], lw=1.2); ax.set_xlim(-6, 30); ax.set_ylim(-0.7, 2.75)
    ax.set_title("New ground each adds (% Vendi)", color=t["ink"], fontsize=14, loc="left")
    from matplotlib.patches import Patch
    lg = ax.legend(handles=[Patch(color=t["a"], label="Claude adds to ChatGPT"), Patch(color=t["b"], label="ChatGPT adds to Claude")],
                   loc="upper right", frameon=False, fontsize=13, handlelength=1.0)
    for txt in lg.get_texts(): txt.set_color(t["ink"])
    fig.subplots_adjust(left=0.15, right=0.99, top=0.88, bottom=0.12)
    fig.savefig(R / f"overlap-{mode}.png", facecolor=t["bg"])
    plt.close(fig)
print("wrote", sorted(p.name for p in R.glob("overlap-*.png")))
