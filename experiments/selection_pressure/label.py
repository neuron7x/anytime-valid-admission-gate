"""Label the first 32 draws per task of each generator: the weak verifier (sandboxed) and the official EvalPlus
evaluator. Resumable. Usage: label.py <humaneval data dir> <work dir> <evidence dir>"""
import gzip
import hashlib
import json
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from avag.sandbox import run

MODELS, N = ("chatgpt_temp_0.8", "starcoder_temp_0.8", "codegen-2b_temp_0.8"), 32
data, W, E = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
here = Path(__file__).resolve().parent
if not (W / "suite").exists():  # the first experiment's suite, built by its own code
    subprocess.run([sys.executable, str(here.parent / "humaneval" / "prepare.py"), str(data), str(W)], check=True)
S = W / "suite"
draws, programs = [], {}
for m in MODELS:
    z = zipfile.ZipFile(data / f"{m}.zip")
    for name in z.namelist():
        task_dir, idx = name.split("/")[-2:] if name.endswith(".py") else (None, None)
        if task_dir and task_dir != "HumanEval_32" and int(idx[:-3]) < N:
            code = z.read(name)
            sha = hashlib.sha256(code).hexdigest()
            draws.append({"model": m, "task": task_dir.replace("_", "/"), "idx": int(idx[:-3]), "sha": sha})
            programs[(task_dir, sha)] = code
draws.sort(key=lambda r: (r["model"], int(r["task"].split("/")[1]), r["idx"]))
print(len(draws), "draws,", len(programs), "distinct programs")

done = {(r["task"], r["sha"]) for r in map(json.loads, open(W / "verifier.jsonl"))} if (W / "verifier.jsonl").exists() else set()


def verify(key):
    task_dir, sha = key
    p = W / "programs" / task_dir / sha[:16]
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{task_dir}.py").write_bytes(programs[key])
    return {"task": task_dir.replace("_", "/"), "sha": sha, "verifier": run(["python3", f"{S}/verify.py", str(p)], [S, p], 10, 2048)}


todo = sorted(k for k in programs if (k[0].replace("_", "/"), k[1]) not in done)
with ThreadPoolExecutor(2) as ex, open(W / "verifier.jsonl", "a") as out:
    for r in ex.map(verify, todo):
        out.write(json.dumps(r) + "\n")
        out.flush()

official = W / "official.jsonl"
if not (W / "official_eval_results.json").exists():
    with open(official, "w") as f:
        for (task_dir, sha), code in sorted(programs.items()):
            f.write(json.dumps({"task_id": task_dir.replace("_", "/"), "solution": code.decode()}) + "\n")
        # the evaluator refuses a file that lacks any of the 164 tasks; HumanEval/32 is excluded, so it gets a
        # placeholder whose label is never read
        f.write(json.dumps({"task_id": "HumanEval/32", "solution": "def find_zero(xs):\n    return 0.0\n"}) + "\n")
    subprocess.run(["evalplus.evaluate", "--dataset", "humaneval", "--samples", str(official), "--parallel", "2"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ev = json.load(open(W / "official_eval_results.json"))["eval"]
truth = {(t, hashlib.sha256(e["solution"].encode()).hexdigest()): e["base_status"] == "pass" and e["plus_status"] == "pass"
         for t, es in ev.items() for e in es}
verdict = {(r["task"], r["sha"]): r["verifier"] for r in map(json.loads, open(W / "verifier.jsonl"))}
E.mkdir(parents=True, exist_ok=True)
with gzip.GzipFile(E / "draws.jsonl.gz", "wb", mtime=0) as f:
    f.writelines((json.dumps(r, sort_keys=True) + "\n").encode() for r in draws)
with gzip.GzipFile(E / "labels.jsonl.gz", "wb", mtime=0) as f:
    for (task, sha) in sorted(verdict):
        f.write((json.dumps({"task": task, "sha": sha, "verifier": verdict[(task, sha)], "correct": truth[(task, sha)]},
                            sort_keys=True) + "\n").encode())
print("labels:", len(verdict), "verifier-passing:", sum(v == 0 for v in verdict.values()), "correct:", sum(truth.values()))
