# Disposition of the critical defect protocol

Version 0.1 of this project (`provenance-gates`) was reviewed against a ten-point defect register (D1–D10) with a
ten-step iteration protocol (I1–I10). This file records what was done with each point. Three outcomes occur:

- **closed**: the defect is removed and a test fails if the fix is removed;
- **closed differently**: the defect is real, the prescribed remedy is not the right one, and another was built;
- **rejected**: the prescribed remedy does not do what it claims, and the reason is given with evidence.

A point is never marked closed on the strength of an argument alone. Where something remains, it is named as a
residual risk with the reason it cannot be reduced from inside the gate.

| | Defect | Outcome | Residual |
| --- | --- | --- | --- |
| D1 / I1 | Canaries are externally supplied and are the sole trust root | closed | dominance assumption C1 |
| D2 / I2 | No distributional stress of the verifier | closed differently | — |
| D3 / I3 | Verifier runs unsandboxed | closed, one deviation | kernel attack surface |
| D4 / I4 | Bound is batch-local; repeated attempts inflate error | closed, more strongly than asked | — |
| D5 / I5 | Integrity stops at the last line | closed as far as internal means reach | rollback needs an outside witness |
| D6 / I6 | No measurement of residual risk after release | closed differently | reports are assertions |
| D7 / I7 | Runtime environment outside the identity | closed for what can be measured | unpinned base system |
| D8 / I8 | Single writer enforced only by `flock` | signatures closed, consensus rejected | — |
| D9 / I9 | Audit sampling and labelling are external | closed | truth of human labels; seed grinding |
| D10 / I10 | Fixed alpha, simple quantile | rejected as specified, with evidence | — |

## D1 / I1. Canary generation is internal

There is no longer any way to hand the gate a canary. `calibrate` derives every canary from a sample the verifier
accepted, by one of five mutation operators at a site chosen by a SHA-256 stream seeded with the hash of the
calibration record. Each canary record stores parent, operator and draw index; `verify --deep` regenerates every
mutant from its record and compares addresses. Tests: `test_deep_verification_rehashes_objects_and_regenerates_canaries`,
`tests/test_mutate.py`.

Two things the protocol did not anticipate had to be solved to make this usable.

*Equivalent mutants.* A mutant is not known to be wrong. In the first end-to-end run, 11 of 30 relational mutants of
correct insertion sorts were accepted: turning `>` into `>=` in the inner loop changes nothing observable when
integers are sorted. Counted as false accepts such mutants are conservative, and they close the gate. With a reference available, `calibrate --oracle-cmd`
labels every mutant and sets the correct ones aside; without one, every accepted mutant counts against the verifier
(assumption C3 in `guarantee.md`).

*Dilution.* Mutants that break syntax are rejected by any verifier and would average away the informative ones.
Operators are strata, and the gate uses the worst stratum's bound. Python files are mutated at syntax-tree nodes so
that comments, docstrings and string literals are never touched.

**Residual.** That the generator's wrong outputs are accepted no more often than the hardest stratum of mutants (C1)
is still an assumption. It cannot be discharged from inside: a verifier's verdicts carry no information about the
samples on which it errs. The gate handles it the only two ways available: it tests it (audits, D9) and it offers
a basis that does not use it (reference basis).

## D2 / I2. Distributional equivalence by a KS or Wasserstein test: closed differently

The prescribed remedy compares surface statistics of canaries and candidates (token entropy, AST depth, trace length)
and refuses calibration beyond a "physics-derived threshold". Two objections.

1. C1 is a statement about the conditional probability of acceptance *given that a sample is wrong*. It is not
   identified by the marginal distribution of any surface feature. Passing such a test gives no support to C1.
2. No derivation of the threshold exists; "justified by the verifier's measured sensitivity" restates the problem.

What was built instead: canaries are one-edit neighbours of the generator's own accepted samples, so their surface
distribution equals the candidates' by construction and needs no test. One consequence was found by the test suite
itself: when wrong samples are among the accepted, their truth-preserving mutants are still wrong, a reference
confirms that, the verifier accepts them, and the measured false-accept rate closes the gate
(`test_confirmed_canaries_inherit_the_defect_of_a_wrong_parent_and_expose_the_hole`). Drift of the generator after
calibration is the case this cannot see, and that is what audits are for
(`test_canary_basis_releases_until_the_generator_drifts_and_an_audit_refutes_it`).

## D3 / I3. Mandatory sandbox: closed, with one deviation

Every verifier and reference run happens inside `avag/sandbox.py`: a fresh size-capped tmpfs root reached by
`pivot_root`; base system, pinned paths, suite and sample mounted read-only; no network devices; private PID, IPC and
UTS namespaces; an empty environment; address-space, CPU and core limits; and a second user namespace, which makes the
kernel lock the read-only flags against the verifier. There is no option to disable it. The sandbox script is hashed
into the suite identity. The verifier runs on the gate's stored copy of the sample, never on the path it was given,
which also closes the gap between hashing and running.

Attacks in `tests/test_sandbox.py`, run as root in development: writes to sample, suite, `/usr`, `/etc`; remounting
read-write, directly and from a nested user namespace; reading a host file and the host environment; network devices;
processes left running after exit and after timeout; memory and scratch-space exhaustion. All fail.

**Deviation.** No seccomp-bpf filter. Assembling a BPF program with the standard library would be the least
reviewable code in the repository, and a wrong filter is worse than none.

**Residual.** The kernel's system-call surface is reachable from inside. For a hostile verifier, run the gate itself
inside a virtual machine or a user-space kernel. "Any attempt to escape records a permanent rejection" was not built:
attempts are not observable in general; they fail by construction instead.

## D4 / I4. Sequential validity: closed, more strongly than asked

The prescribed remedy, alpha-spending across release attempts, is not sufficient. A fixed-sample bound is invalid at a
data-dependent sample size no matter how the level is split across attempts. Measured on version 0.1's own bounds
(table in `guarantee.md`, section 6): under continuous monitoring a Clopper–Pearson bound at nominal 0.025 was
violated on 10% to 28% of paths, a binomial quantile on 17% to 30%.

Version 1 replaces both with time-uniform bounds built from nonnegative supermartingales and Ville's inequality. One
`alpha` covers the pair's entire history; there is nothing left to spend and no attempt count to exhaust. Canaries
accumulate and are never replaced, so recalibrating until the number looks good is not a strategy. The policy,
including the precision bar, is registered before the first verdict and is immutable, which removes threshold
shopping (version 0.1's own test suite released at 0.95 after being refused at 0.99).

Under the reference basis the inference is design-based and spending is the right tool. One gap had to be closed
there: an audit that looks bad could be discarded by adding one sample and drawing again. Every audit of pending
samples now pays a share of the budget whether or not a release uses it (`test_reference_basis_census_and_sample`).

## D5 / I5. Head anchoring: closed as far as internal means reach

- `verify` refuses to run without an anchor (`--head`, `--witness` or `--pubkey`).
- With `--key`, every writing invocation ends with an Ed25519 seal over the head. Because each record commits to its
  predecessor, one signature covers every record before it; per-record signatures would add nothing.
- With `--witness`, every new head is appended to a file, and `verify` requires that every witnessed head is still in
  the chain and that the last one is the current head.

**Residual.** Rolling the ledger back to an earlier sealed state is invisible to the seal
(`test_witness_sees_rollback_which_a_seal_cannot` shows both halves). Detecting rollback requires state the writer
cannot rewrite; this is a property of the problem, not of the implementation. The gate provides the hook. Where the
witness file lives (another host, write-once storage, a signed git history, a public transparency log) is a deployment
decision the gate cannot make or enforce from inside.

## D6 / I6. Post-release risk: closed differently

The prescribed rule, "if the measured degradation exceeds the precision claim, revoke", compares quantities with no
functional relation: no map from tail perplexity or a Vendi score to the share of wrong samples in a batch is known.
A downstream metric is also an assertion the gate cannot check.

What was built: a tripwire. Limits per metric are registered in the policy; `released` prints a manifest hash that
names the dataset snapshot; `report` must cite a manifest the pair actually released and a metric that has a limit;
a value above the limit closes the pair and revokes its releases (`test_downstream_tripwire`). An assertion is allowed
to close the gate and never to open it.

## D7 / I7. Environment in the identity: closed for what can be measured

The suite identity now covers the command, the suite tree, every pinned path with its tree hash, timeout, repeats,
memory limit, the hash of the verifier executable, the hash of the sandbox script, the util-linux version, and the
platform (kernel release, architecture, CPU model and microcode). A kernel update yields a new identity and therefore
a new calibration; that is the intended strictness. Disagreement between repeated runs is a rejection, so hardware
non-determinism that changes a verdict is caught per sample. Test: `test_every_measured_ingredient_changes_the_id`.

**Residual.** `/usr` and `/etc` are visible read-only but hashed only if pinned (`--pin /usr` works and costs a full
tree hash per invocation). A container image digest is not observable from inside the container.

## D8 / I8. Multi-writer protocol: signatures closed, consensus rejected

Signatures are in (D5). Threshold signatures and Byzantine consensus are rejected: a gate is one writer by design, a
ledger is its log, and replicated agreement would add an attack surface without changing a single statement in
`guarantee.md`. Local concurrency is serialised by `flock` and tested with six processes
(`test_parallel_writers_keep_one_chain_and_missing_directories_are_made`).

## D9 / I9. Audited audit: closed

The audit sample is a function of the ledger: the gate appends a `draw` record that commits to pool and size, and the
sample is the ids that sort first under SHA-256 of that record's hash and the id. A labels file must cover exactly the
drawn ids and is recorded by hash; alternatively the gate runs a reference command itself, in the sandbox, which makes
the audit a measurement. `verify` recomputes every draw and every refutation decision and rejects an audit record that
hides a wrong sample (`test_verification_needs_an_anchor_and_replays_every_decision`).

**Residual.** Whether a human label is true. A writer who appends records until a draw looks favourable ("grinding")
is not prevented; a public randomness beacon would remove this and is not implemented.

## D10 / I10. Tighter concentration: rejected as specified

The proposal was an empirical-Bernstein or self-bounding inequality "using the observed variance of the canary
process". For Bernoulli observations the variance is a function of the mean, so a variance-adaptive bound has nothing
to adapt to, and the exact binomial bound is already the tightest fixed-sample statement. Measured: on 21 `(k, n)`
pairs the empirical-Bernstein bound was looser than Clopper–Pearson every time, by 1.02× to 2.80×.

What the bound actually lacked was validity over time (D4). The finite-sample proof asked for is in `guarantee.md`
and the unit tests check the bounds against exact probabilities, not simulations. Dependence between verdicts is
handled by the martingale formulation: the count bound assumes a conditional rate, not independence.

## Defects the protocol did not list

Found while building and closed in this version:

1. **Threshold shopping.** Thresholds given at release time can be lowered until the release passes. Policies are now
   pre-registered and immutable.
2. **Time of check, time of use.** Version 0.1 hashed a path and then ran the verifier on that path. The verifier now
   runs on the stored, re-hashed copy.
3. **Discarded looks.** Described under D4.
4. **Equivalent mutants and dilution.** Described under D1.
5. **A refuted bound was repairable.** Version 0.1 reopened a pair after recalibration. Refutation is now terminal.
6. **Decisions were not reproducible by a third party.** `verify` now replays them.

## Acceptance criterion

> No quantity that opens the gate may be an unmeasured assertion.

Table in `guarantee.md`, section 5. The single exception, a human labelling under the reference basis, is where ground
truth enters and is bound to a ledger-derived sample.

> The system must be able to state, for any released batch, a concrete upper bound on the number of wrong samples
> that survives independent re-verification.

Every release record carries `wrong_bound`; `audit --pool released` is the independent re-verification; a
contradiction between the two is terminal.
