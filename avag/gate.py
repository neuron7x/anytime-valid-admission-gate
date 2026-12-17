"""The gate. Every decision is a pure function of the ledger; every observation is made here, not reported.

A pair is one generator under one suite. Its policy is registered before its first verdict and never
changes. Two bases can open the gate for a pair:

  canary     the verifier's false-accept rate, measured on mutants of samples it accepted, bounds the
             number of wrong samples among everything accepted so far (anytime-valid);
  reference  a uniform sample of each pending batch, drawn with a ledger-derived seed, is labelled by an
             independent reference, and the exact hypergeometric bound on the rest must clear.

An audit of released samples that contradicts the bound, or a downstream report beyond a pre-registered
limit, closes the pair for good and revokes what it released.
"""
from __future__ import annotations

import os
import shutil
from decimal import Decimal
from pathlib import Path

from . import __version__
from .canon import Rng, canonical, read_tree, sha, tree_hash, tree_id, write_tree
from .ledger import Ledger, rid
from .mutate import OPS, mutate
from .sandbox import Suite
from .stats import PPB, eps_upper, fp_upper, hyper_rejects, hyper_upper, spend

AUDIT_MAX = 400  # an audit record lists the wrong ids it found and must fit one ledger line


# ---------------------------------------------------------------- pure functions of the ledger

def state(recs: list[dict], sid: str, gen: str) -> dict:
    """Everything the ledger says about one pair."""
    s = {"policy": None, "n": 0, "accepted": [], "last": -1, "upto": 0, "bound": 0, "found": 0, "looks": 0,
         "audits": 0, "draw": None, "audit": None, "wrong": set(), "dead": None, "manifests": set(), "canaries": {}}
    for r in recs:
        if r.get("suite") != sid:
            continue
        kind = r["kind"]
        if kind == "canary" and r["confirmed"] is not False:  # a mutant the reference calls correct is no canary
            stratum = s["canaries"].setdefault(r["op"], [0, 0])
            stratum[0] += r["accepted"]
            stratum[1] += 1
        if r.get("generator") != gen:
            continue
        if kind == "policy":
            s["policy"] = r
        elif kind == "verdict":
            s["n"], s["last"] = s["n"] + 1, r["seq"]
            if r["accepted"]:
                s["accepted"].append(r["sample"])
        elif kind == "draw":
            s["draw"] = r
        elif kind == "audit":
            s["draw"] = None
            s["wrong"].update(r["wrong"])
            if r["pool"] == "released":
                s["audits"], s["found"] = s["audits"] + 1, s["found"] + len(r["wrong"])
            else:
                s["audit"], s["looks"] = r, s["looks"] + 1
            if r["falsified"]:
                s["dead"] = "an audit refuted the bound"
        elif kind == "release":
            s["audit"] = None
            if r["released"]:
                s["upto"], s["bound"], s["found"] = r["accepted"], r["wrong_bound"], 0
                s["manifests"].add(r["manifest"])
        elif kind == "report" and r["violated"]:
            s["dead"] = "a downstream report exceeded its limit"
    return s


def pending(s: dict) -> list[str]:
    return [i for i in s["accepted"][s["upto"]:] if i not in s["wrong"]]


def released(s: dict) -> list[str]:
    return [] if s["dead"] else [i for i in s["accepted"][:s["upto"]] if i not in s["wrong"]]


def manifest(ids: list[str]) -> str:
    """Identity of a dataset snapshot: what a training run cites and a downstream report refers to."""
    return sha(canonical(sorted(ids)))


def decide(s: dict) -> dict:
    """The decision fields of the next release record of a pair. Raises if no decision can be made."""
    policy = s["policy"]
    if policy["basis"] == "canary":
        share = policy["alpha"] // (2 * len(OPS))
        eps = max((eps_upper(k, n, share) for k, n in s["canaries"].values()), default=PPB)
        pool = len(s["accepted"]) - len(s["wrong"])
        bound = max(fp_upper(s["n"], eps, policy["alpha"] // 2) - len(s["wrong"]), 0)
        total, extra = bound, {"canaries": {op: list(c) for op, c in sorted(s["canaries"].items())}, "eps_upper": eps}
    else:
        audit = s["audit"]
        if audit is None or audit["upto"] != s["last"]:
            raise ValueError("the pending batch has no current audit: run `audit --pool pending` first")
        share = spend(policy["alpha"], s["looks"])  # every audit of pending samples is one look, used or not
        found = len(audit["wrong"])
        pool = audit["size"] - found
        bound = (hyper_upper(found, audit["size"], audit["n"], share) if share else audit["size"]) - found
        total, extra = max(s["bound"] - s["found"], 0) + bound, {"audit": audit["seq"], "share": share}
    precision = (pool - bound) * PPB // pool if 0 < pool >= bound else 0
    ok = bool(pending(s)) and precision >= policy["min_precision"]
    after = [i for i in s["accepted"] if i not in s["wrong"]]
    return {"basis": policy["basis"], "candidates": s["n"], "accepted": len(s["accepted"]), "wrong_bound": total,
            "precision_lower": precision, "released": ok, "manifest": manifest(after) if ok else None, **extra}


def drawn(recs: list[dict], draw: dict) -> list[str]:
    """The audit sample: the n ids of the pool that sort first under SHA-256(record hash of the draw, id)."""
    s = state(recs[:draw["seq"]], draw["suite"], draw["generator"])
    pool = pending(s) if draw["pool"] == "pending" else released(s)
    seed = rid(draw)
    return sorted(pool, key=lambda i: sha((seed + i).encode()))[:draw["n"]]


def refuted(recs: list[dict], draw: dict, wrong: int) -> bool:
    """Does finding `wrong` wrong samples in this draw contradict the bound claimed when it was drawn?"""
    if draw["pool"] != "released":
        return False
    s = state(recs[:draw["seq"]], draw["suite"], draw["generator"])
    share = spend(s["policy"]["audit_alpha"], s["audits"] + 1)
    return hyper_rejects(wrong, draw["size"], max(s["bound"] - s["found"], 0), draw["n"], share)


def replay(recs: list[dict]) -> None:
    """Recompute every release and audit decision from the records before it; raise on any mismatch."""
    for i, r in enumerate(recs):
        try:
            if r["kind"] == "release":
                expect = decide(state(recs[:i], r["suite"], r["generator"]))
                ok = all(r.get(k) == v for k, v in expect.items())
            elif r["kind"] == "audit":
                draw = recs[r["draw"]]
                ok = (draw["kind"], draw["suite"], draw["generator"]) == ("draw", r["suite"], r["generator"]) \
                    and set(r["wrong"]) <= set(drawn(recs, draw)) \
                    and r["falsified"] == refuted(recs, draw, len(r["wrong"]))
            else:
                ok = True
        except (KeyError, IndexError, TypeError, ValueError):
            ok = False
        if not ok:
            raise ValueError(f"{r.get('kind')} at seq {i} does not follow from the ledger")


# ---------------------------------------------------------------- operations

def ppb(text: str) -> int:
    """'0.99' -> 990000000, exactly."""
    value = Decimal(text) * PPB
    if value != int(value) or not 0 < value < PPB:
        raise ValueError(f"need a number in (0, 1) with at most 9 decimals, got {text}")
    return int(value)


class Gate:
    def __init__(self, home: Path):
        self.home, self.led, self.objects = Path(home), Ledger(Path(home) / "ledger.jsonl"), Path(home) / "objects"

    def _put(self, tree: dict[str, bytes]) -> Path:
        """Store a sample under its content address and return the verified stored copy."""
        path = self.objects / tree_id(tree)
        if not path.exists():
            tmp = self.objects / f".tmp-{os.getpid()}"
            shutil.rmtree(tmp, ignore_errors=True)
            write_tree(tree, tmp)
            os.replace(tmp, path)
        if tree_hash(path) != path.name:
            raise ValueError(f"object store is corrupt at {path}")
        return path

    def _pair(self, suite: Suite, gen: str) -> tuple[list[dict], dict]:
        recs = self.led.records()
        replay(recs)  # a decision that does not follow from the ledger is never built upon
        s = state(recs, suite.id, gen)
        if s["policy"] is None:
            raise ValueError("no policy for this suite and generator: register one first")
        if s["dead"]:
            raise ValueError(f"this pair is closed: {s['dead']}")
        return recs, s

    def policy(self, suite: Suite, gen: str, basis: str, min_precision: str, alpha: str, audit_alpha: str,
               audit_n: int, limits: list[str]) -> int:
        """pre-register the rule for one generator under one suite; it cannot be changed afterwards"""
        if state(self.led.records(), suite.id, gen)["policy"]:
            raise ValueError("this pair already has a policy; policies are immutable")
        if not 1 <= audit_n <= AUDIT_MAX:
            raise ValueError(f"--audit-n must be in 1..{AUDIT_MAX}")
        parsed = dict(item.split("=", 1) for item in limits)
        if not all(Decimal(value).is_finite() for value in parsed.values()):
            raise ValueError("every --limit must be a finite number")
        self.led.append("policy", {"suite": suite.id, "generator": gen, "basis": basis, "version": __version__,
                                   "spec": suite.spec,
                                   "min_precision": ppb(min_precision), "alpha": ppb(alpha),
                                   "audit_alpha": ppb(audit_alpha), "audit_n": audit_n, "limits": parsed})
        print(f"policy registered for suite {suite.id[:12]} generator {gen}")
        return 0

    def check(self, suite: Suite, gen: str, samples: list[Path]) -> int:
        """run the verifier on candidate samples and record every verdict, accepted or not"""
        recs, _ = self._pair(suite, gen)
        seen = {r.get("sample") or r.get("mutant") for r in recs if r.get("suite") == suite.id}
        clean = True
        for path in samples:
            stored = self._put(read_tree(path))
            if stored.name in seen:
                print(f"DUPLICATE {stored.name} {path}")
                clean = False
                continue
            seen.add(stored.name)
            ok, codes = suite.accepts(stored)
            self.led.append("verdict", {"suite": suite.id, "generator": gen, "sample": stored.name,
                                        "exit_codes": codes, "accepted": ok})
            print(f"{'ACCEPT' if ok else 'REJECT'} {stored.name} {path}")
            clean &= ok
        return 0 if clean else 1

    def calibrate(self, suite: Suite, n: int, oracle: Suite | None) -> int:
        """measure the verifier's false-accept rate on n fresh mutants of samples it accepted"""
        recs = self.led.records()
        mine = [r for r in recs if r.get("suite") == suite.id]
        wrong = {i for r in mine if r["kind"] == "audit" for i in r["wrong"]}
        parents = [r["sample"] for r in mine if r["kind"] == "verdict" and r["accepted"] and r["sample"] not in wrong]
        if not parents:
            raise ValueError("no accepted samples to mutate under this suite yet")
        seen = {r.get("sample") or r.get("mutant") for r in mine}
        cal = self.led.append("calibration", {"suite": suite.id, "n": n})
        seed = rid(cal)
        parents.sort(key=lambda i: sha((seed + i).encode()))
        made = accepted = equivalent = draw = 0
        while made < n and draw < 50 * n:
            parent = parents[draw % len(parents)]
            tree = read_tree(self.objects / parent)
            for op in OPS[draw % len(OPS):] + OPS[:draw % len(OPS)]:  # strata take turns
                mutant = mutate(tree, op, Rng(f"{seed}/{draw}/{op}"))
                if mutant is not None and tree_id(mutant) not in seen:
                    stored = self._put(mutant)
                    seen.add(stored.name)
                    ok, codes = suite.accepts(stored)
                    confirmed = None if oracle is None else not oracle.accepts(stored)[0]
                    self.led.append("canary", {"suite": suite.id, "cal": cal["seq"], "draw": draw, "parent": parent,
                                               "op": op, "mutant": stored.name, "exit_codes": codes, "accepted": ok,
                                               "confirmed": confirmed, "oracle": oracle.id if oracle else None})
                    if not ok:
                        shutil.rmtree(stored)  # a rejected mutant can be regenerated from its record
                    if confirmed is False:
                        equivalent += 1
                    else:
                        made, accepted = made + 1, accepted + ok
                    break
            draw += 1
        print(f"{made} canaries, {accepted} accepted by the verifier"
              + (f"; {equivalent} mutants the reference calls correct were set aside" if oracle else ""))
        return 0

    def audit(self, suite: Suite, gen: str, pool: str, oracle: Suite | None, labels: Path | None) -> int:
        """draw a ledger-seeded sample of a pool and label it with a reference; exit 2 if that refutes the bound"""
        recs, s = self._pair(suite, gen)
        draw = s["draw"]
        if draw is None:
            if labels:
                raise ValueError("there is no open draw to label: run audit without --labels first")
            ids = pending(s) if pool == "pending" else released(s)
            if not ids:
                raise ValueError(f"nothing {pool} to audit")
            draw = self.led.append("draw", {"suite": suite.id, "generator": gen, "pool": pool, "upto": s["last"],
                                            "size": len(ids), "n": min(s["policy"]["audit_n"], len(ids))})
            recs = self.led.records()
        ids = drawn(recs, draw)
        if oracle:
            wrong = [i for i in ids if not oracle.accepts(self.objects / i)[0]]
        elif labels:
            given = dict(line.split() for line in labels.read_text().splitlines() if line.strip())
            if set(given) != set(ids) or not set(given.values()) <= {"ok", "wrong"}:
                raise ValueError("labels must give `<id> ok|wrong` for exactly the drawn ids")
            wrong = [i for i in ids if given[i] == "wrong"]
        else:
            print("\n".join(f"{i} {self.objects / i}" for i in ids))
            return 0
        falsified = refuted(recs, draw, len(wrong))
        self.led.append("audit", {"suite": suite.id, "generator": gen, "draw": draw["seq"], "pool": draw["pool"],
                                  "upto": draw["upto"], "size": draw["size"], "n": draw["n"], "wrong": sorted(wrong),
                                  "oracle": oracle.id if oracle else None,
                                  "labels": sha(labels.read_bytes()) if labels else None, "falsified": falsified})
        print(f"{'FALSIFIED' if falsified else 'RECORDED'} {len(wrong)} wrong in {draw['n']} of {draw['size']} {draw['pool']}")
        return 2 if falsified else 0

    def release(self, suite: Suite, gen: str) -> int:
        """release the pending accepted samples if the pre-registered bound clears"""
        _, s = self._pair(suite, gen)
        if not pending(s):
            raise ValueError("nothing pending")
        decision = decide(s)
        self.led.append("release", {"suite": suite.id, "generator": gen, **decision})
        print(f"{'RELEASED' if decision['released'] else 'REFUSED'} precision >= {decision['precision_lower'] / PPB:.6f}, "
              f"at most {decision['wrong_bound']} wrong among the released")
        return 0 if decision["released"] else 1

    def released(self, suite: Suite, gen: str) -> int:
        """print the content addresses the training buffer may load, then the manifest that names this set"""
        recs = self.led.records()
        replay(recs)  # this is what a training run loads: a forged release must not reach it
        ids = released(state(recs, suite.id, gen))
        print("\n".join([*ids, f"# manifest {manifest(ids)}"]))
        return 0

    def report(self, suite: Suite, gen: str, snapshot: str, metric: str, value: str) -> int:
        """record a downstream measurement against a pre-registered limit; exit 2 and revoke if it is exceeded"""
        _, s = self._pair(suite, gen)
        if metric not in s["policy"]["limits"] or snapshot not in s["manifests"]:
            raise ValueError("the metric must have a limit in the policy and the manifest must name a past release")
        violated = Decimal(value) > Decimal(s["policy"]["limits"][metric])
        self.led.append("report", {"suite": suite.id, "generator": gen, "manifest": snapshot, "metric": metric,
                                   "value": value, "limit": s["policy"]["limits"][metric], "violated": violated})
        print(f"{'VIOLATED' if violated else 'WITHIN'} {metric} = {value}, limit {s['policy']['limits'][metric]}")
        return 2 if violated else 0

    def status(self, suite: Suite, gen: str) -> int:
        """show what the ledger says about a pair and what a release would decide now"""
        s = state(self.led.records(), suite.id, gen)
        print(f"suite {suite.id}\ngenerator {gen}\nstate {s['dead'] or ('open' if s['policy'] else 'no policy')}")
        print(f"candidates {s['n']}, accepted {len(s['accepted'])}, released {len(released(s))}, "
              f"pending {len(pending(s))}, known wrong {len(s['wrong'])}")
        for op, (k, n) in sorted(s["canaries"].items()):
            print(f"canaries {op}: {k} accepted of {n}")
        if s["policy"] and not s["dead"]:
            try:
                d = decide(s)
                print(f"a release now: {'yes' if d['released'] else 'no'}, precision >= {d['precision_lower'] / PPB:.6f} "
                      f"(needs {s['policy']['min_precision'] / PPB:.6f}), at most {d['wrong_bound']} wrong")
            except ValueError as e:
                print(f"a release now: no, {e}")
        return 0

    def deep(self, recs: list[dict]) -> None:
        """Re-hash every stored object and regenerate every canary from its record."""
        for path in self.objects.iterdir():
            if not path.name.startswith(".") and tree_hash(path) != path.name:
                raise ValueError(f"object {path.name} does not match its address")
        for r in recs:
            if r["kind"] == "canary":
                again = mutate(read_tree(self.objects / r["parent"]), r["op"],
                               Rng(f"{rid(recs[r['cal']])}/{r['draw']}/{r['op']}"))
                if again is None or tree_id(again) != r["mutant"]:
                    raise ValueError(f"canary at seq {r['seq']} cannot be regenerated from its record")
