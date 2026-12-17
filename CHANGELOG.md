# Changelog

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
