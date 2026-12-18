# Roadmap

Every item is a claim with the observation that would refute it. An item moves to the changelog only when its
refutation test exists and passes. Negative results stay here, struck through, with the measurement.

| # | Claim to establish | Refuted if | Status |
| --- | --- | --- | --- |
| R1 | Canary rate bounds calibrated at search budget k remain valid at k' > k once the budget is part of the stratum key | a pre-registered run shows false-accept rate above the bound at k' | open; motivated by [`selection_pressure`](experiments/selection_pressure/REPORT.md) |
| R2 | A syscall filter (seccomp) on top of namespaces closes the sandbox gaps listed in [`failure-modes.md`](docs/failure-modes.md) without changing any decision | any test in the escape suite passes with the filter on and fails with it off, or a decision changes | open |
| R3 | Near-duplicate detection (normalised AST hash) removes the "renamed copy is a new sample" limit | measured false-merge rate of distinct samples above 0 on the HumanEval corpus | open |
| R4 | A second independent reference lowers the reference-basis bound without a new assumption | the bound is looser than with one reference, or an assumption appears in the proof | open |
| R5 | The canary basis certifies precision for a non-code domain (arithmetic, SQL, regex) with domain-specific mutation operators | the assumption "wrong outputs are accepted no more often than the hardest mutant" fails there by more than the bound's width | open |
| R6 | An independent party reproduces both experiments from `make experiment` / `make selection` | any count differs, or a pre-registered outcome changes | one replication on file (humaneval); selection pending |

Not planned: a learned verifier, a score-based gate, anything that reads a verdict from the caller.
