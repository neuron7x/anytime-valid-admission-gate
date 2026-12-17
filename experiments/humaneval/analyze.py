"""Every number of REPORT.md from the evidence directory alone. Usage: analyze.py <evidence dir> [out.json]

Inputs: truth.jsonl.gz (independent verifier and reference labels), ledger.jsonl.gz (the gate's full ledger) and
evalplus_labels.jsonl.gz (the official EvalPlus evaluator's labels). Deterministic: the same evidence gives the
same bytes, which tools/check_evidence.py compares with the published results.json.
"""
import gzip
import json
import random
import sys
from pathlib import Path

from scipy.stats import beta, fisher_exact

from avag.canon import canonical, sha
from avag.stats import hyper_upper, spend

MODELS = ["chatgpt_temp_0.8", "starcoder_temp_0.8", "codegen-2b_temp_0.8"]


def cp(k, n, a=0.05):  # one-sided 95% Clopper-Pearson (lower, upper)
    return (beta.ppf(a, k, n - k + 1) if k else 0.0, beta.ppf(1 - a, k + 1, n - k) if k < n else 1.0)


def load(path):
    return [json.loads(line) for line in gzip.open(path, "rt")]


def analyze(E: Path) -> dict:
    truth, recs = load(E / "truth.jsonl.gz"), load(E / "ledger.jsonl.gz")
    official = {(r["model"], r["task"], r["sha"]): r["base"] == "pass" and r["plus"] == "pass"
                for r in load(E / "evalplus_labels.jsonl.gz")}
    for r in truth:
        r["id"] = sha(canonical([[r["task"].replace("/", "_") + ".py", r["sha"]]]))
    agree, dis = {m: [0, 0] for m in MODELS}, []
    for r in truth:
        same = official[(r["model"], r["task"], r["sha"])] == (r["reference"] == 0)
        agree[r["model"]][0 if same else 1] += 1
        if not same:
            dis.append([r["model"], r["task"], r["sha"]])
    gate_v = {r["sample"]: r for r in recs if r["kind"] == "verdict"}
    judged = [r for r in truth if r["id"] in gate_v and gate_v[r["id"]]["generator"] == r["model"]]
    mism = sum(gate_v[r["id"]]["accepted"] != (r["verifier"] == 0) for r in judged)
    rel = {r["generator"]: r for r in recs if r["kind"] == "release"}
    rows = {}
    for m in MODELS:
        js = [r for r in judged if r["model"] == m]
        acc = [r for r in js if gate_v[r["id"]]["accepted"]]
        wrong = [r for r in js if r["reference"] != 0]
        aw = [r for r in acc if r["reference"] != 0]
        lo, hi = cp(len(aw), len(wrong))
        rows[m] = dict(N=len(js), A=len(acc), W=len(wrong), AW=len(aw), r=len(aw) / len(wrong), r_lo=lo, r_hi=hi,
                       prec=1 - len(aw) / len(acc), B=rel[m]["wrong_bound"], eps_u=rel[m]["eps_upper"] / 1e9,
                       released=rel[m]["released"])
    wrong_ids = {r["id"] for r in truth if r["reference"] != 0}
    can = [r for r in recs if r["kind"] == "canary" and r["confirmed"]]
    strata = {}
    for op in sorted({r["op"] for r in can}):
        cs = [r for r in can if r["op"] == op]
        k = sum(r["accepted"] for r in cs)
        ok = [r for r in cs if r["parent"] not in wrong_ids]
        strata[op] = dict(n=len(cs), k=k, q=k / len(cs), lo=cp(k, len(cs))[0], hi=cp(k, len(cs))[1],
                          n_okparent=len(ok), k_okparent=sum(r["accepted"] for r in ok))
    c, s = rows[MODELS[0]], strata["relop"]
    fisher = fisher_exact([[c["AW"], c["W"] - c["AW"]], [s["k"], s["n"] - s["k"]]], alternative="greater").pvalue
    rng, share, ref = random.Random(0), spend(50_000_000, 1), {}
    for m in MODELS:  # the reference basis replayed on the same accepted batches (exploratory)
        a, aw = rows[m]["A"], rows[m]["AW"]
        n, out = min(400, a), []
        for _ in range(500):
            w = sum(i < aw for i in rng.sample(range(a), n))
            bound, pool = hyper_upper(w, a, n, share) - w, a - w
            out.append(((pool - bound) / pool, (aw - w) <= bound, (pool - (aw - w)) / pool))
        med = lambda xs: sorted(xs)[len(xs) // 2] if len(xs) % 2 else sum(sorted(xs)[len(xs) // 2 - 1:][:2]) / 2
        ref[m] = dict(audit_n=n, median_prec_lower=med([o[0] for o in out]),
                      share_clearing_090=sum(o[0] >= 0.9 for o in out) / len(out),
                      bound_held=sum(o[1] for o in out) / len(out), median_true_prec_released=med([o[2] for o in out]))
    return {"rows": rows, "strata": strata, "agreement": agree, "disagreements": dis, "gate_vs_independent_mismatch": mism,
            "judged": len(judged), "truth": len(truth), "equivalent": sum(1 for r in recs if r["kind"] == "canary"
                                                                          and r["confirmed"] is False),
            "eps_u": rows[MODELS[0]]["eps_u"], "fisher_p": fisher, "reference_sim": ref}


if __name__ == "__main__":
    result = analyze(Path(sys.argv[1]))
    text = json.dumps(result, indent=1, default=float)
    (open(sys.argv[2], "w").write(text) if len(sys.argv) > 2 else print(text))
