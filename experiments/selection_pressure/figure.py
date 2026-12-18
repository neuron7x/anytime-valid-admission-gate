"""Figure of the selection-pressure report, from results.json. Usage: figure.py <results.json> <out.png>"""
import json
import sys

import matplotlib.pyplot as plt

NAMES = {"chatgpt_temp_0.8": "ChatGPT", "starcoder_temp_0.8": "StarCoder", "codegen-2b_temp_0.8": "CodeGen-2B"}
COLORS = {"chatgpt_temp_0.8": "#1f4e9c", "starcoder_temp_0.8": "#c06a00", "codegen-2b_temp_0.8": "#3f8f5f"}
MARKERS = {"chatgpt_temp_0.8": "o", "starcoder_temp_0.8": "s", "codegen-2b_temp_0.8": "^"}
KS = [1, 2, 4, 8, 16, 32]


def draw(res, width=6.6):
    fig, (a, b) = plt.subplots(1, 2, figsize=(width, 2.9), gridspec_kw={"wspace": 0.45})
    for m, r in res.items():
        f = [r["by_k"][str(k)]["F"] for k in KS]
        a.plot(KS, f, marker=MARKERS[m], color=COLORS[m], ms=4.5, lw=1.4)
        a.text(36, f[-1], NAMES[m], va="center", color=COLORS[m])
        solved = [r["by_k"][str(k)]["solved"] for k in KS]
        wrong = [r["by_k"][str(k)]["G"] for k in KS]
        b.plot(KS, wrong, marker=MARKERS[m], color=COLORS[m], ms=4.5, lw=1.4)
        b.plot(KS, solved, marker=MARKERS[m], color=COLORS[m], ms=4.5, lw=1.0, ls="--", mfc="white")
        b.text(36, solved[-1], NAMES[m], va="center", color=COLORS[m])
    for ax in (a, b):
        ax.set_xscale("log", base=2)
        ax.set_xticks(KS, [str(k) for k in KS])
        ax.set_xlabel("programs drawn per task (k)")
    a.set_xlim(0.8, 60)
    b.set_xlim(0.8, 60)
    a.set_ylim(bottom=0)
    a.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    a.set_ylabel("wrong among answers")
    a.set_title("More search, more wrong answers\nthat the tests accept", loc="left")
    b.set_ylim(0, 1)
    b.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    b.set_ylabel("share of tasks")
    b.plot([], [], color="black", lw=1.0, ls="--", marker="o", mfc="white", ms=4.5, label="answered correctly")
    b.plot([], [], color="black", lw=1.4, marker="o", ms=4.5, label="answered wrongly")
    b.legend(loc="upper left", handletextpad=0.4, borderaxespad=0.1)
    b.set_title("Search buys correct answers and\nwrong ones together", loc="left")
    return fig, a, b


if __name__ == "__main__":
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9, "xtick.labelsize": 8,
                         "ytick.labelsize": 8, "legend.fontsize": 8, "legend.frameon": False,
                         "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 400,
                         "savefig.bbox": "tight"})
    fig, *_ = draw(json.load(open(sys.argv[1])))
    fig.savefig(sys.argv[2])
