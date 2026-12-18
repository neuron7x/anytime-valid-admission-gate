#!/usr/bin/env python3
"""Re-derive every number of experiments/humaneval/REPORT.md's tables from the published evidence and compare.

Fails if the ledger is not the one that was published (pinned head), if any recorded decision does not follow from
it, or if a count in results.json does not follow from the ledger and the truth labels.
"""
import gzip
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

from avag.canon import canonical, sha
from avag.gate import replay
from avag.ledger import Ledger, rid

HEAD = "bbcca435645e9f1c2b525cda220b4e481ba7d84a805a7fc70a55d0e6de3b9121"
E = Path(__file__).resolve().parent.parent / "experiments" / "humaneval" / "evidence"
FROZEN = {  # what ran, and what was reported; a finished experiment is never edited
    "PROTOCOL.md": "7e0bb044ad63dc7721e858f42afd0d70ba4cde33b2a9da8a868c9a0cd60e5eb2",
    "verify.py": "b34c841495018575a039797592f4ce838a01e57f9db81895d4d408b728b9e1c2",
    "reference.py": "1fc2150c47831214093d2b7f2533a6eec0c5285552703e8be25901ee35e06345",
    "prepare.py": "2f2efac8a3baafbb8ea35a560a6eb9f01350112ba203bbe992889ea12ea3c385",
    "groundtruth.py": "398586c7baabbc6cd05433c276c56a0e3c917b1c510f433539ebc74584899817",
    "run.sh": "cd2f38ef69d8992a42bcc28d3a1b0667927ac7e2d1ec933b9e9b704928c70aef",
    "figure.py": "ae7d1890ca7607070f11f7f3a0dcca0a4aa175e9a228726dce05d778d245c93e",
    "REPORT.md": "22e0a09c09488194682d01aa5cf8a9dba2f98f53ca76e6786e873b060257d89e",
    "fa_rates_and_bounds.png": "b342842ad0bbcff986b23380e4a75db20b8fe8f0dc8ec5239067da219bb4c4a7",
}
for name, digest in FROZEN.items():
    assert sha(E.parent.joinpath(name).read_bytes()) == digest, f"experiments/humaneval/{name} was edited"

with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, "ledger.jsonl").write_bytes(gzip.decompress((E / "ledger.jsonl.gz").read_bytes()))
    recs = Ledger(Path(tmp, "ledger.jsonl")).records()
assert rid(recs[-1]) == HEAD, "the evidence ledger is not the published one"
replay(recs)

truth = {}
for r in map(json.loads, gzip.open(E / "truth.jsonl.gz", "rt")):
    name = r["task"].replace("/", "_") + ".py"
    truth[(r["model"], sha(canonical([[name, r["sha"]]])))] = r["reference"] != 0
claimed = json.load(open(E / "results.json"))
verdicts = [r for r in recs if r["kind"] == "verdict"]
release = {r["generator"]: r for r in recs if r["kind"] == "release"}
wrong_ids = {i for (_, i), wrong in truth.items() if wrong}
for g, c in claimed["rows"].items():
    mine = [(r["accepted"], truth[(g, r["sample"])]) for r in verdicts if r["generator"] == g]
    got = {"N": len(mine), "A": sum(a for a, _ in mine), "W": sum(w for _, w in mine), "AW": sum(a and w for a, w in mine),
           "B": release[g]["wrong_bound"], "released": release[g]["released"]}
    assert all(c[k] == v for k, v in got.items()), (g, got)
for op, c in claimed["strata"].items():
    cs = [r for r in recs if r["kind"] == "canary" and r["confirmed"] and r["op"] == op]
    assert (c["n"], c["k"]) == (len(cs), sum(r["accepted"] for r in cs)), op
assert claimed["eps_u"] * 10**9 == release[next(iter(release))]["eps_upper"]
assert claimed["agreement"] and all(bad == 0 for _, bad in claimed["agreement"].values())
spec = importlib.util.spec_from_file_location("analyze", E.parent / "analyze.py")
analyze = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyze)
for d in (E, E.parent / "replication-2026-12-18"):
    assert json.loads(json.dumps(analyze.analyze(d), default=float)) == json.load(open(d / "results.json")), \
        f"{d.name}/results.json does not follow from its evidence"
# experiment 2: selection pressure
S = E.parent.parent / "selection_pressure"
FROZEN_2 = {
    "PROTOCOL.md": "2e4bd43f558efb506acbe6c8c7541874a7377810e10de43b3ffd202448b1ff67",
    "label.py": "74a9bbb2144739ae05218ac076c06c715388cf307889b309393236a7f6e9cd4c",
    "analyze.py": "1f9177462310319c672f0649fc1023e7c330610437d157f6397de66f562d48e9",
    "figure.py": "cde71358cda727814bef2e76ff6e407a6ca9b309f98b826b1ec507d4805a1235",
    "REPORT.md": "1e293d1c1bae317f3dc5fd055c31d83479e17f842857b06cb90289239ed440af",
    "selection_pressure.png": "f7924eb57240a4d2c0805f9559de098d8a1d879d7dd24cbe61a8ed35e3b7d0d6",
}
for name, digest in FROZEN_2.items():
    assert sha(S.joinpath(name).read_bytes()) == digest, f"experiments/selection_pressure/{name} was edited"
spec2 = importlib.util.spec_from_file_location("selection", S / "analyze.py")
selection = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(selection)
assert json.loads(json.dumps(selection.analyze(S / "evidence"))) == json.load(open(S / "evidence" / "results.json")), \
    "selection_pressure/results.json does not follow from its evidence"
print("selection pressure OK: results.json regenerated from 15,648 draws;", len(FROZEN_2), "frozen files intact")
print(f"evidence OK: original and replication results.json regenerated from their evidence; {len(FROZEN)} frozen files intact, {len(recs)} records, head pinned, {len(release)} release decisions replayed, "
      f"{len(claimed['rows'])} generators and {len(claimed['strata'])} strata re-derived; "
      f"{len(wrong_ids)} programs labelled wrong")
sys.exit(0)
