# Failure paths

> If there are several ways to do a job and one of them leads to catastrophe, someone will choose it.

This file lists the ways in which a gate like this one can release wrong data. For each path it states whether this
implementation leaves that path open, and if it closes it, which mechanism does so and which test proves it.
"Closed" means two things. The path is refused by construction, and `tools/mutants.py` shows that the named test
fails when the guard is removed. "Open" means the path cannot be closed from inside the gate. Each open path is named
with the measure that bounds it.

## Paths that open the gate wrongly

| # | Path | Status | Mechanism | Test |
| --- | --- | --- | --- | --- |
| 1 | The caller reports a passing verdict | closed | the gate runs the verifier itself; no command accepts a verdict | `test_canary_basis_releases_until_the_generator_drifts_and_an_audit_refutes_it` |
| 2 | The verifier is run on a different file than the one hashed | closed | the verifier runs on the gate's stored, re-hashed copy | `test_deep_verification_rehashes_objects_and_regenerates_canaries` |
| 3 | The verifier writes to the sample, the suite or the host, or reaches the network | closed | mandatory sandbox: read-only mounts locked by a second user namespace, no network devices | `test_sample_suite_and_system_are_read_only`, `test_there_is_no_network` |
| 4 | A flaky verifier passes once | closed | every repeat must pass, and the first failure settles the verdict | `test_repeats_stop_at_the_first_failure_and_file_placeholder_fails_closed` |
| 5 | The verifier, its environment or its limits change after calibration | closed | the suite identity covers files, command, executable, sandbox, platform and limits | `test_every_measured_ingredient_changes_the_id` |
| 6 | Easy canaries flatter the rate | closed | canaries are made by the gate from accepted samples; the worst stratum counts | `test_the_worst_stratum_sets_the_rate_and_known_wrong_samples_leave_the_bound` |
| 7 | Recalibrating, or looking again, until the bound passes | closed | bounds are valid at every time; canaries accumulate; every audit of pending samples pays its share of the budget | `test_false_accept_bound_holds_at_every_time_at_once`, `test_every_look_is_charged_and_found_samples_leave_the_batch` |
| 8 | Lowering the bar until the release passes | closed | the policy is registered before the first verdict and is immutable | `test_canary_basis_releases_until_the_generator_drifts_and_an_audit_refutes_it` |
| 9 | Drawing audit samples by hand, or labelling only convenient ones | closed | the draw derives from the ledger; labels must cover exactly the drawn ids | `test_reference_basis_census_and_sample` |
| 10 | Editing a release or audit record and re-chaining the ledger | closed | every command that builds on the ledger, and the command that hands data to training, first recomputes every decision | `test_a_forged_decision_never_reaches_the_training_buffer` |
| 11 | Editing the last record, or truncating the ledger | closed if anchored | `verify` refuses to run without a pinned head, a seal or a witness | `test_verification_needs_an_anchor_and_replays_every_decision` |
| 12 | Rolling back to an earlier, validly sealed ledger | closed if witnessed | a witness file outside the writer's reach | `test_witness_sees_rollback_which_a_seal_cannot` |
| 13 | Reopening a refuted generator | closed | refutation is terminal and revokes all releases | `test_canary_basis_releases_until_the_generator_drifts_and_an_audit_refutes_it` |
| 14 | A downstream limit that nothing can exceed (`NaN`) | closed | limits must be finite | `test_downstream_tripwire` |
| 15 | Floating-point rounding differing between machines | closed | decisions are integer functions; `Decimal` exp and ln are correctly rounded | `test_values_agree_with_an_independent_float_implementation` |

## Paths that stay open

| # | Path | Why it cannot be closed from inside | What bounds it |
| --- | --- | --- | --- |
| A | The generator's errors are subtler than any mutant (assumption C1 false) | a verifier's verdicts carry no information about where it errs | audits refute the bound and close the pair. On HumanEval, C1 held for ChatGPT only because the bound is wide (`experiments/humaneval/REPORT.md`). Prefer the reference basis. |
| B | The reference or a human labeller is wrong | ground truth has to enter from outside | the reference command runs sandboxed and is part of the record; labels are bound to the draw by hash |
| C | A kernel exploit escapes the sandbox | the sandbox uses namespaces, not a hypervisor | run the gate inside a virtual machine for a hostile verifier |
| D | The writer appends records until a draw looks favourable | the seed is the writer's own record | a public randomness beacon (not implemented) |
| E | The witness file lives where the writer can rewrite it | where it lives is a deployment decision | put it on another host, on write-once storage, or in a signed public history |
| F | A wrong sample that differs only in formatting from a rejected one | identity is exact bytes | none: such a copy is judged anew by the verifier |

## How the open paths fail

Path F is harmless: a reformatted copy is judged anew by the verifier, like any other sample. Path A can release wrong
samples beyond the bound, but an audit by the reference detects that and the refutation is terminal. Paths B to E
can let wrong data through without warning. Each of them therefore depends on the external measure named in its row,
and a deployment that omits that measure keeps the risk.
