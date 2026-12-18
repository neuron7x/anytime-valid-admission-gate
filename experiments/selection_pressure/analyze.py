"""Every number of the selection-pressure report from the evidence alone. Usage: analyze.py <evidence dir> [out.json]

Best-of-k is computed exactly from the per-task counts; only the confidence bounds use resampling (seed 0)."""
import gzip
import json
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

import numpy as np

MODELS = ["chatgpt_temp_0.8", "starcoder_temp_0.8", "codegen-2b_temp_0.8"]
KS, N, B = [1, 2, 4, 8, 16, 32], 32, 10_000


def curves(a, b, c, k):
    """Per-task answer probability P_t(k) and conditional wrong-answer probability q_t, as arrays."""
    p = np.array([1 - comb(ci, k) / comb(N, k) for ci in c])
    q = np.divide(b, a + b, out=np.zeros(len(a)), where=(a + b) > 0)
    return p, q


def summarize(a, b, c, k):
    p, q = curves(a, b, c, k)
    return {"F": float((p * q).sum() / p.sum()), "G": float((p * q).mean()), "answered": float(p.mean()),
            "solved": float((p * (1 - q)).mean())}


def analyze(E: Path) -> dict:
    label = {(r["task"], r["sha"]): r for r in map(json.loads, gzip.open(E / "labels.jsonl.gz", "rt"))}
    counts = defaultdict(Counter)
    for d in map(json.loads, gzip.open(E / "draws.jsonl.gz", "rt")):
        r = label[(d["task"], d["sha"])]
        counts[(d["model"], d["task"])]["a" if r["verifier"] == 0 and r["correct"] else "b" if r["verifier"] == 0 else "c"] += 1
    out, rng = {}, np.random.default_rng(0)
    for m in MODELS:
        tasks = sorted(t for (mm, t) in counts if mm == m)
        a, b, c = (np.array([counts[(m, t)][x] for t in tasks]) for x in "abc")
        assert ((a + b + c) == N).all()
        res = {"tasks": len(tasks), "draws": int(N * len(tasks)), "verifier_pass_wrong": int(b.sum()),
               "verifier_pass_correct": int(a.sum()), "holes": int(((a == 0) & (b > 0)).sum()),
               "by_k": {str(k): summarize(a, b, c, k) for k in KS}}
        idx = rng.integers(0, len(tasks), size=(B, len(tasks)))
        for name in ("F", "G"):
            diffs = []
            for row in idx:
                s1, s32 = summarize(a[row], b[row], c[row], 1), summarize(a[row], b[row], c[row], 32)
                diffs.append(s32[name] - s1[name])
            point = res["by_k"]["32"][name] - res["by_k"]["1"][name]
            res[f"d{name}"] = {"point": point, "lower95": float(np.quantile(diffs, 0.05)), "held": bool(np.quantile(diffs, 0.05) > 0)}
        p1, q = curves(a, b, c, 1)
        p32, _ = curves(a, b, c, 32)
        hole = (a == 0) & (b > 0)  # tasks where the verifier passes only wrong programs
        res["wrong_answers_from_holes"] = {"k1": float((p1 * q)[hole].sum()), "k32": float((p32 * q)[hole].sum()),
                                           "all_k1": float((p1 * q).sum()), "all_k32": float((p32 * q).sum())}
        out[m] = res
    return out


if __name__ == "__main__":
    text = json.dumps(analyze(Path(sys.argv[1])), indent=1)
    (open(sys.argv[2], "w").write(text) if len(sys.argv) > 2 else print(text))
