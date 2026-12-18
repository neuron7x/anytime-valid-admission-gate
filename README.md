<div align="center">

<img src="assets/banner.svg" alt="Anytime-Valid Admission Gate: no sample enters a training buffer on an assertion" width="860">

<br>

[![ci](https://github.com/neuron7x/anytime-valid-admission-gate/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/neuron7x/anytime-valid-admission-gate/actions/workflows/ci.yml)
[![CodeQL](https://github.com/neuron7x/anytime-valid-admission-gate/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/neuron7x/anytime-valid-admission-gate/actions/workflows/codeql.yml)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/neuron7x/anytime-valid-admission-gate/badge)](https://scorecard.dev/viewer/?uri=github.com/neuron7x/anytime-valid-admission-gate)
[![Release](https://img.shields.io/github/v/release/neuron7x/anytime-valid-admission-gate?display_name=tag&sort=semver)](https://github.com/neuron7x/anytime-valid-admission-gate/releases)
[![Python](https://img.shields.io/badge/python-3.10%20%E2%80%93%203.13-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Dependencies](https://img.shields.io/badge/runtime%20dependencies-0-brightgreen)](pyproject.toml)
[![License: MIT](https://img.shields.io/github/license/neuron7x/anytime-valid-admission-gate)](LICENSE)

[![Pre-registered](https://img.shields.io/badge/experiments-pre--registered-6f42c1)](experiments/humaneval/PROTOCOL.md)
[![Safeguards](https://img.shields.io/badge/safeguard%20removals%20noticed-47%2F47-2ea44f)](tools/mutants.py)
[![Replicated](https://img.shields.io/badge/HumanEval%20experiment-replicated-2ea44f)](experiments/humaneval/replication-2026-12-18/README.md)
[![Cite](https://img.shields.io/badge/cite-CITATION.cff-blue)](CITATION.cff)

**No sample enters a training buffer on an assertion.**

`avag` · one small package · Python standard library · Linux

[Guarantee](docs/guarantee.md) · [Failure modes](docs/failure-modes.md) · [Ledger](docs/ledger.md) · [Research programme](research/VERIFIABILITY.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

</div>

---

A generator produces candidate training samples and a verifier filters them. What reaches the training buffer is
then only as good as the verifier is on the samples where it is wrong, and nothing in the verifier's own verdicts
says how often that is. `avag` is the gate between the two. It runs the verifier itself in a sandbox, measures the
verifier's false-accept rate on canaries it manufactures, and releases samples only under a bound that stays valid no
matter how often or when it is checked. Every decision is a function of an append-only ledger that anyone can replay.

## Start

    make            # list everything
    make demo       # the whole story in a minute: admit, drift, audit, refute, close
    make fast       # every local CI gate except the safeguard harness, with a verdict table
    make check      # all of them (about 12 minutes)
    make evidence   # both published experiments, regenerated from their evidence in seconds
    make experiment # the HumanEval experiment from scratch (about 30 minutes)
    make selection  # the selection-pressure experiment from scratch (about an hour)

## The four rules

1. **Measure, do not accept reports.** The gate executes the verifier, on its own stored copy of the sample, inside a
   namespace sandbox that cannot be switched off. It never reads an exit code, a score or a flag from the caller.
2. **Pre-register.** The precision bar and the error budget of a generator are fixed before its first verdict and
   cannot be changed afterwards.
3. **Accumulate, never replace.** Verdicts, canaries and audits are only ever appended. The bounds are valid at
   every time simultaneously, so looking again costs nothing and recalibrating until it passes is not a strategy.
4. **Fail closed, and stay closed.** No evidence means no release. A bound that an audit refutes closes the
   generator for good and revokes what it released.

## How it works

```mermaid
flowchart LR
    G[generator] -->|candidates| C[check<br/>sandboxed verifier]
    C -->|every verdict| L[(ledger<br/>hash chain)]
    C -->|accepted samples| S[(object store<br/>content-addressed)]
    S -->|one-edit mutants| K[calibrate<br/>canaries]
    K --> L
    S -->|ledger-seeded sample| A[audit<br/>reference]
    A --> L
    L --> D{release<br/>bound clears?}
    D -->|yes| B[training buffer<br/>manifest id]
    D -->|no| X[refused]
    B -.->|downstream report| L
    A -.->|bound refuted| R[closed, releases revoked]
```

## Two ways to open the gate

| Basis | Evidence | Assumes | Bound |
| --- | --- | --- | --- |
| `canary` | false-accept rate of the verifier on mutants of samples it accepted, per mutation operator | wrong outputs of the generator are accepted no more often than the hardest kind of mutant | at most `f(N)` wrong among everything accepted, at every time, with probability `1 - alpha` |
| `reference` | a uniform, ledger-seeded sample of each pending batch, labelled by an independent reference | the reference is right | exact hypergeometric bound on the wrong samples left in the batch |

The canary basis needs no ground truth and is honest about what it cannot know: its assumption is tested by audits
and a failed test is terminal. The reference basis needs no assumption about the verifier at all. Statements, proofs
and numbers are in [`docs/guarantee.md`](docs/guarantee.md).

## A complete run

`sh examples/claims/demo.sh` plays this in about a minute. Samples are files of four arithmetic claims. The verifier
checks that every claim is true; the reference also requires every number to be below 100, so a file of true claims
with a large number sits in a hole of the verifier.

```console
$ avag policy --basis canary --min-precision 0.5 --audit-n 400
policy registered for suite 24063b37900e generator demo

$ avag check <40 correct samples>
     40 ACCEPT

$ avag release        # no canaries yet
REFUSED precision >= 0.000000, at most 40 wrong among the released

$ avag calibrate --n 300 --oracle-cmd ...
300 canaries, 0 accepted by the verifier; 142 mutants the reference calls correct were set aside

$ avag release
RELEASED precision >= 0.600000, at most 16 wrong among the released

$ avag check <40 samples from the hole>
     40 ACCEPT

$ avag release        # the calibration is stale
RELEASED precision >= 0.675000, at most 26 wrong among the released

$ avag audit --pool released --oracle-cmd ...
FALSIFIED 40 wrong in 80 of 80 released
(exit 2)

$ avag released
# manifest 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945

$ avag verify --head $(avag head) --deep
OK 529 records; head d40899718502013d3b6ae5c3b5e3166dd349a5bc2261513e801cb5558e451dea
```

The canaries are seeded by the ledger's history, which includes the suite identity (kernel and CPU) and the clock,
so another run shows other canaries, another number set aside and another head; the decisions do not change. The verifier accepted all 80 samples. The canary bound admitted them, because no one-edit mutant of a correct
sample reaches the hole. The audit found 40 wrong where the bound allowed 26, and the generator was closed. Had the
calibration been run after the drift, the gate would have refused on its own: mutants of a wrong sample stay wrong,
the reference says so, the verifier accepts them, and the measured rate closes the gate
(`test_confirmed_canaries_inherit_the_defect_of_a_wrong_parent_and_expose_the_hole`).

## Use

    pip install .                 # or: python -m avag ...

    S='--suite suite/ --cmd "python3 {suite}/check.py {file}" --timeout 10'

    avag policy    $S --generator g1 --basis canary --min-precision 0.99
    avag check     $S --generator g1 out/*                       # every verdict is recorded
    avag calibrate $S --n 3000 [--oracle-cmd "..."]              # mutants of accepted samples
    avag release   $S --generator g1
    avag released  $S --generator g1                             # ids to load, then the manifest id
    avag audit     $S --generator g1 --pool released --oracle-cmd "..."   # or draw, label by hand, --labels
    avag report    $S --generator g1 --manifest <id> --metric tail_ppl --value 11.8
    avag status    $S --generator g1
    avag --witness /mnt/worm/heads --key gate.key check ...      # seal and witness every write
    avag verify --pubkey gate.pub --deep

`{suite}` is the verifier's directory, `{sample}` the sample directory, `{file}` the sample's only file. Exit codes:
`0` done, `1` refused or rejected, `2` a bound was refuted and the generator is closed.
Record formats, identities and anchors are in [`docs/ledger.md`](docs/ledger.md).

**How many canaries.** With no canary accepted, the measured rate bound is about `6/n` per mutation operator at the
default budget; the false-accept bound is then roughly that rate times the number of candidates. A precision of 0.99
on a generator the verifier accepts half the time needs a rate bound of about 0.002, which is about 3,000 clean
canaries per operator, and some 20,000 candidates before the bound settles below 1%. `avag status` shows the bound a
release would get.

## What is measured and what is asserted

| Input | | Can open the gate | Can close it |
| --- | --- | --- | --- |
| Verifier and reference verdicts | measured by the gate, sandboxed | with a bound | yes |
| Canaries | made and run by the gate; regenerable from the ledger | with a bound | yes |
| Audit sample | derived from the ledger | — | — |
| Human labels | asserted, bound to exactly the drawn ids | under the reference basis | yes |
| Policy | asserted once, immutable | sets the bar | — |
| Downstream report | asserted | no | yes |

## Evidence

Everything below was produced on 2026-12-05 on Linux 6.18 (x86-64), Python 3.13, util-linux 2.39, OpenSSL 3.0.

- **Tests.** `python -m unittest discover -s tests`: 50 tests, about 95 seconds, most of it sandboxed end-to-end
  runs. The statistics are checked against *exact* probabilities of ever violating a bound, not simulations. The
  sandbox is attacked from inside, as root: writes, remounts, host files, environment, network, stray processes,
  memory. The ledger is rewritten by a forger who re-chains it, and replay catches every changed decision.
- **Fixed-sample bounds are not valid under monitoring; these are.** Probability of ever violating a bound at
  nominal 0.025 within 20,000 observations: Clopper–Pearson 0.10 to 0.28 and a binomial quantile 0.17 to 0.30,
  against 0.016 to 0.022 and 0.005 to 0.009 for the two processes used here. The price is a rate bound 1.1 to 1.6
  times wider.
- **Every safeguard has a test that notices its removal.** `python tools/mutants.py` deletes 47 safeguards one at a
  time, after checking that each named test passes on the real source: 47 of 47 removals were noticed.
- **The gate measured its own tests.** `tools/self_calibrate.sh` mutates the core and uses its unit tests as the
  verifier. Over five rounds the share of mutants the tests let through fell from 22 of 150 to 10 of 200; every
  survivor that was a real hole became a test. The last ten and their disposition are in
  [`evidence/self/`](evidence/self/README.md).
- **Tested on real LLM code, pre-registered.** On 3,837 programs from ChatGPT, StarCoder and CodeGen-2B, with the
  original HumanEval tests as verifier and HumanEval+ as truth, the canary bound held for all three generators and
  the gate released nothing: the bound was 4 to 11 times too loose. The tests' false-accept rate rose with model
  strength, from 2.8% to 15.7%, and ChatGPT's wrong programs passed more often than any class of mutants. The
  reference basis, replayed on the same batches, released at precision 0.90. Full report:
  [`experiments/humaneval/REPORT.md`](experiments/humaneval/REPORT.md). An independent re-run from scratch
  (`make experiment`) reproduced every count and every pre-registered outcome; ChatGPT's excess over the worst
  mutant class strengthened to p = 0.0008
  ([`replication-2026-12-18`](experiments/humaneval/replication-2026-12-18/README.md)).
- **Proposals that were tested and rejected**, with the measurements, are in
  [`docs/defect-protocol.md`](docs/defect-protocol.md): an empirical-Bernstein bound (looser than the exact bound in
  21 of 21 cases), a distribution test on surface statistics, Byzantine consensus for the ledger.

The suite was also run on Python 3.11 and 3.12. Not run from the build session: the GitHub Actions workflows, Python
3.10 (checked statically only), and any kernel other than the one above.

## Research programme

The gate is the engineering half of a question: can a verifier establish that a system meets its specification,
without relying on the system's own report, when the system is more capable than the verifier?
[`research/VERIFIABILITY.md`](research/VERIFIABILITY.md) gives the definitions, a proof that behavioural tests
cannot tell an aligned system from one that defects only outside what the verifier can check, and a soundness map
of ten verification channels. Its hypothesis, H\*, is that beyond a critical capability gap no channel certifies
correctness without a source of truth whose cost does not grow with the gap; calibrated statistics and anchored
provenance make the unverified remainder measurable and bounded, not zero. Two pre-registered experiments measure
the premise for one behavioural channel, the original HumanEval tests:

| Axis | Experiment | Result |
| --- | --- | --- |
| capability | [`experiments/humaneval`](experiments/humaneval/REPORT.md), replicated | the tests pass 2.8%, 5.6% and 15.7% of the wrong programs of CodeGen-2B, StarCoder and ChatGPT |
| optimisation | [`experiments/selection_pressure`](experiments/selection_pressure/REPORT.md) | best-of-32 against the tests raises the share of tasks answered wrongly from 3–6% to 11–14% for every generator |

## Governance

`main` accepts changes only through pull requests that pass nine required checks: lint, the test suite on Python
3.10 to 3.13, the safeguard-removal harness, an installed-package run of the demo, a re-derivation of the published
experiment from its evidence, and CodeQL. The rules are in `.github/rulesets/main.json`, and `tools/github_setup.sh`
applies them together with secret scanning, push protection and private vulnerability reporting. A tag `vX.Y.Z`
on `main` that equals the package version builds the wheel and source archive, attests their build provenance and
publishes a release. Both experiments run on demand from the Actions tab. Every action is
pinned to a full commit SHA, and only checks reported by GitHub Actions count. What each check catches is in
[`CONTRIBUTING.md`](CONTRIBUTING.md).

## Limits

Every path by which a gate like this could release wrong data, and what closes or bounds it, is in
[`docs/failure-modes.md`](docs/failure-modes.md).


- **The canary basis rests on an assumption, and it is fragile for strong generators.** Wrong outputs must be no
  easier to pass than the hardest stratum of mutants. On HumanEval it held for ChatGPT only by the bound's width.
  The basis also cannot certify precision π unless every stratum's rate is below `(1 − π)` times the generator's
  acceptance rate. Where a reference exists, use the reference basis.
- **Without a reference, equivalent mutants count against the verifier.** That is conservative and can keep the gate
  shut on code whose mutants are often harmless.
- **Human labels are trusted.** They are bound to a ledger-derived sample, not checked.
- **Rollback needs an outside witness.** A seal proves who wrote a ledger, not that it is the latest one. Put the
  witness file where the writer cannot rewrite it.
- **The sandbox is namespaces, not a virtual machine.** There is no system-call filter. For a hostile verifier, run
  the gate inside a VM.
- **Exact duplicates only.** A renamed or reformatted copy is a new sample.
- **Linux only**, one writer per gate directory, unprivileged user namespaces required.

## Repository

    avag/canon.py     canonical JSON, content addresses, the specified random stream
    avag/stats.py     the four bounds; integers in, integers out
    avag/ledger.py    hash chain, seals, witness
    avag/sandbox.py   the sandbox and the measured identity of a suite
    avag/mutate.py    five mutation operators, syntax-tree based for Python
    avag/gate.py      state, decision and replay as pure functions of the ledger; the operations
    avag/cli.py       command line
    assets/           banner and social preview
    tests/            50 tests; scenario.py is a small world with a known truth
    tools/            ci_local.sh (local CI with a verdict table), mutants.py (safeguard removal),
                      self_calibrate.sh and survivors.py (the gate on its own tests),
                      check_evidence.py (the experiment regenerated), github_setup.sh (merge policy on GitHub)
    .github/          workflows (ci, codeql, release with provenance, experiment on demand), ruleset, Dependabot
    Makefile          the entry point
    examples/claims/  the run shown above
    research/         the research programme: definitions, soundness map, hypothesis, evidence
    experiments/      two pre-registered experiments (humaneval, selection_pressure): protocol, code, evidence, report
    evidence/self/    the gate's measurement of its own tests
    docs/             guarantee.md, defect-protocol.md, ledger.md, failure-modes.md

About 980 lines of code and 820 of tests. Version 0.1 was a single module named `provenance-gates`; what changed and
why is in [`CHANGELOG.md`](CHANGELOG.md) and [`docs/defect-protocol.md`](docs/defect-protocol.md).

## References

Full list with DOIs in [`docs/guarantee.md`](docs/guarantee.md). The statistical core follows the line of Ville
(1939), Robbins (1970), Howard, Ramdas, McAuliffe and Sekhon (2021) and Ramdas, Grünwald, Vovk and Shafer (2023) on
time-uniform inference; the canaries follow mutation testing (DeMillo, Lipton and Sayward 1978); canonical form is
RFC 8785; seals are Ed25519 (RFC 8032) through OpenSSL.

## Contributing and citation

[`CONTRIBUTING.md`](CONTRIBUTING.md) · [`SUPPORT.md`](SUPPORT.md) · [`SECURITY.md`](SECURITY.md) · [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) · cite with [`CITATION.cff`](CITATION.cff) (GitHub's “Cite this repository”).
A critique that comes with a measurement is the most useful contribution; the protocol is in [`docs/defect-protocol.md`](docs/defect-protocol.md).

MIT License.
