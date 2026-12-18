# Changelog

## Unreleased

- `tools/claims.py`: every number the README and Makefile state (tests, safeguards, lines) is recomputed in the `evidence` check; a stale or unmatched claim fails.
- `coverage` check: branch coverage of `avag` with a ratchet at 96.9 % (measured 96.9 %, 15 statements and 12 partial branches uncovered, listed in the job log). Now the tenth required check.

## 1.2.0 (2026-12-18)

- `research/VERIFIABILITY.md`: the research programme on verification under capability asymmetry. Definitions, an
  indistinguishability proposition for behavioural channels, a soundness map of ten channels, the corrected
  hypothesis H*, and the mapping of its acceptance criteria to this repository. Sources checked against arXiv,
  Crossref and, for those the argument rests on, the papers' own text.
- `experiments/selection_pressure/`: pre-registered experiment on optimisation pressure. 15,648 draws, exact
  best-of-k, official EvalPlus labels. H5 held for all three generators; H4 held for two of three. The closed form is
  tested against exhaustive enumeration; results regenerate from the evidence in the `evidence` gate.
- `make selection`, and `selection` in the on-demand experiment workflow.

## 1.1.0 (2026-12-17)

- `make`: one entry point for tests, lint, safeguards, demo, evidence, the full experiment, self-calibration, build
  and GitHub setup. `tools/ci_local.sh` runs the CI gates locally with a verdict table.
- The HumanEval experiment reproduces with one command (`make experiment`, or the `experiment` workflow): verified
  download, exclusions, gate, truth labels, official evaluator, evidence export, analysis, figure. The analysis that
  produced `results.json` is now `analyze.py`, and the evidence gate regenerates `results.json` exactly. The official
  EvalPlus labels are part of the evidence.
- Replication of the HumanEval experiment from scratch through `make experiment`: identical counts, every
  pre-registered outcome reproduced (`experiments/humaneval/replication-2026-12-18/`).
- `release` workflow: a version tag builds, attests build provenance and publishes; the tag must equal the version.

- Repository governance: nine required checks on `main` (`.github/rulesets/main.json`), squash or rebase only, no
  force pushes or deletion, conversation resolution, CodeQL alerts of high severity or above block a merge, only
  checks reported by GitHub Actions count. `tools/github_setup.sh` applies it with secret scanning, push protection
  and private vulnerability reporting.
- `tools/check_evidence.py`: pins the finished experiment's files by hash, replays its ledger against the published
  head and re-derives every reported count.
- Lint gate restricted to defect rules (`ruff`: F, B, E9); `mutate.py` uses `itertools.pairwise`.
- `SECURITY.md`, `CONTRIBUTING.md`, pull request template, Dependabot for pinned actions.

## 1.0.2 (2026-12-17)

- Every command that builds on the ledger, and `released`, which feeds training, now replays every recorded
  decision first: a forged release record that keeps the chain intact can no longer reach a training buffer.
- Downstream limits must be finite (`NaN` was accepted and could never be exceeded).
- `docs/failure-modes.md`: every path to a wrong release, closed or open, with its mechanism and test.

## 1.0.1 (2026-12-15)

- Pre-registered experiment on HumanEval with three LLM generators (`experiments/humaneval/`): protocol, code,
  evidence (truth labels, full ledger) and report. No change to the gate.

## 1.0.0 (2026-12-05)

Renamed from `provenance-gates` to Anytime-Valid Admission Gate (`avag`) and rebuilt against the ten-point defect
protocol; the disposition of every point is in `docs/defect-protocol.md`.

- Bounds are valid at every time: exponential e-processes with Ville's inequality replace the fixed-sample
  Clopper–Pearson bound and binomial quantile of 0.1, which were violated on 10% to 30% of monitored paths.
- Canaries are manufactured by the gate from samples it accepted (five mutation operators, syntax-tree based for
  Python), seeded by the ledger and regenerable from their records. External canary sets are gone.
- A second basis for release that needs no assumption about the verifier: a ledger-seeded audit of each pending
  batch by a reference, with an exact hypergeometric bound.
- Mandatory namespace sandbox for every verifier and reference run; the verifier runs on the stored copy.
- Suite identity includes executable, sandbox, platform and pinned paths.
- Policies are pre-registered and immutable. A refuted bound closes the pair for good.
- Audit samples are drawn from the ledger; labels are bound to the drawn ids; a reference command can be run by
  the gate itself.
- Downstream tripwire: a report above a pre-registered limit revokes releases.
- `verify` refuses to run without an anchor and replays every decision; Ed25519 seals and a witness file.
- No float takes part in a decision; with a fixed clock the ledger is byte-reproducible.

## 0.1.0 (2026-12-05)

First version: single module, caller-supplied canary directory, fixed-sample bound, hash-chained ledger.
