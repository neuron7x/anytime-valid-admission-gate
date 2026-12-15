"""Figure 1 of the report, from results.json. Usage: figure.py <results.json> <out.png>"""
import json
import sys

import matplotlib.pyplot as plt
from scipy.stats import beta

NAMES = {"chatgpt_temp_0.8": "ChatGPT", "starcoder_temp_0.8": "StarCoder", "codegen-2b_temp_0.8": "CodeGen-2B"}
OPS = {"relop": "comparison flipped", "const": "constant +1", "arith": "arithmetic swapped",
       "drop": "statement deleted", "logic": "logic swapped"}
FOCAL, GREY = "#1f4e9c", "#7a7a7a"


def ci(k, n):  # two-sided 95% Clopper-Pearson
    return (beta.ppf(0.025, k, n - k + 1) if k else 0.0, beta.ppf(0.975, k + 1, n - k) if k < n else 1.0)


def draw(res, width=6.4):
    rows, strata, eps_u = res["rows"], res["strata"], res["eps_u"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(width, 3.0), gridspec_kw={"width_ratios": [1.3, 1], "wspace": 0.72})
    items = [(NAMES[m], r["AW"], r["W"], FOCAL, "o") for m, r in rows.items()] + \
            [(OPS[o], s["k"], s["n"], GREY, "s") for o, s in sorted(strata.items(), key=lambda kv: -kv[1]["q"])]
    for i, (label, k, n, colour, marker) in enumerate(items):
        y = len(items) - 1 - i - (0.6 if i >= 3 else 0)
        lo, hi = ci(k, n)
        a.plot([lo, hi], [y, y], color=colour, lw=1.4, solid_capstyle="butt")
        a.plot(k / n, y, marker, color=colour, ms=5.5)
        a.text(-0.012, y, f"{label} ({k}/{n})", ha="right", va="center", transform=a.get_yaxis_transform())
    a.text(-0.012, len(items) - 0.35, "models", ha="right", color=FOCAL, fontweight="bold", transform=a.get_yaxis_transform())
    a.text(-0.012, len(items) - 4.0, "mutants", ha="right", color="#555555", fontweight="bold", transform=a.get_yaxis_transform())
    a.axvline(eps_u, color=GREY, ls="--", lw=0.9)
    a.text(eps_u - 0.004, -0.95, "gate's bound on\nworst operator", ha="right", va="bottom", color="#555555")
    a.set_yticks([])
    a.spines["left"].set_visible(False)
    a.set_xlim(0, 0.25)
    a.set_ylim(-1.1, len(items) - 0.1)
    a.set_xlabel("wrong programs the tests accept")
    a.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    a.set_title("The strongest model's errors pass\nthe tests more often than any mutant", loc="left")
    for i, (m, r) in enumerate(rows.items()):
        y, true, bound = 2 - i, r["AW"], r["B"]
        b.plot([true, bound], [y, y], color="#c9c9c9", lw=1.2, zorder=1)
        b.plot(true, y, "o", color=FOCAL, ms=6, zorder=2)
        b.plot(bound, y, "o", mfc="white", mec="black", mew=1.1, ms=6, zorder=2)
        b.text(true, y + 0.22, str(true), ha="center", color=FOCAL)
        b.text(bound, y + 0.22, str(bound), ha="center")
    b.set_yticks([2, 1, 0], [NAMES[m] for m in rows])
    b.set_ylim(-0.6, 2.9)
    b.set_xlim(0, 360)
    b.set_xlabel("wrong programs among those accepted")
    b.plot([], [], "o", color=FOCAL, ms=6, label="true count")
    b.plot([], [], "o", mfc="white", mec="black", ms=6, label="gate's bound")
    b.legend(loc="lower right", handletextpad=0.3, borderaxespad=0.1)
    b.set_title("The bound held but was 4 to 11 times\ntoo loose to release anything", loc="left")
    return fig, a, b


if __name__ == "__main__":
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9, "xtick.labelsize": 8,
                         "ytick.labelsize": 9, "legend.fontsize": 8, "legend.frameon": False,
                         "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 400,
                         "savefig.bbox": "tight"})
    fig, *_ = draw(json.load(open(sys.argv[1])))
    fig.savefig(sys.argv[2])
