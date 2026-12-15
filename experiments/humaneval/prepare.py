"""Build the suite (verifier, reference, expected outputs) and select the samples. Deterministic.
Usage: prepare.py <data dir> <work dir>"""
import copy, gzip, hashlib, json, os, pickle, shutil, sys, time, zipfile
from pathlib import Path

K, MODELS = 8, ("chatgpt_temp_0.8", "starcoder_temp_0.8", "codegen-2b_temp_0.8")
data, work = Path(sys.argv[1]), Path(sys.argv[2])
here = Path(__file__).resolve().parent
(work / "suite" / "ref").mkdir(parents=True)
for name in ("verify.py", "reference.py"):
    shutil.copy(here / name, work / "suite" / name)
tasks = {r["task_id"]: r for r in map(json.loads, gzip.open(data / "HumanEvalPlus-v0.1.10.jsonl.gz"))}
json.dump({t: {"test": r["test"], "entry_point": r["entry_point"]} for t, r in tasks.items()},
          open(work / "suite" / "tests.json", "w"), sort_keys=True)
gt_time = {}
for t, r in tasks.items():  # trusted canonical solutions give the expected outputs and the time limits
    g = {}
    exec(r["prompt"] + r["canonical_solution"], g)
    inputs, expected, limits = r["base_input"] + r["plus_input"], [], []
    for inp in inputs:
        t0 = time.perf_counter()
        expected.append(g[r["entry_point"]](*copy.deepcopy(inp)))
        limits.append(max(1.0, 4 * (time.perf_counter() - t0)))
    gt_time[t] = sum(limits) / 4
    pickle.dump({"entry_point": r["entry_point"], "atol": r["atol"], "inputs": inputs, "expected": expected,
                 "limits": limits}, open(work / "suite" / "ref" / (t.replace("/", "_") + ".pkl"), "wb"), protocol=4)
rows = []
for model in MODELS:
    z = zipfile.ZipFile(data / f"{model}.zip")
    by_task = {}
    for name in z.namelist():
        if name.endswith(".py"):
            by_task.setdefault(name.split("/")[-2], set()).add(z.read(name))
    for task in sorted(by_task):
        for code in sorted(by_task[task], key=lambda c: hashlib.sha256(c).hexdigest())[:K]:
            h = hashlib.sha256(code).hexdigest()
            path = work / "samples" / model / task / h[:16]
            path.mkdir(parents=True)
            (path / f"{task}.py").write_bytes(code)
            rows.append({"model": model, "task": task.replace("_", "/"), "sha": h, "path": str(path)})
with open(work / "samples.jsonl", "w") as out:
    out.writelines(json.dumps(r) + "\n" for r in rows)
print(len(rows), "samples;", {m: sum(r["model"] == m for r in rows) for m in MODELS})
print("slowest canonical totals (s):", sorted(((round(v, 2), t) for t, v in gt_time.items()), reverse=True)[:5])
