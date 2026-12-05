# provenance-gates

Verifier-calibrated admission gate for synthetic training data, with a tamper-evident ledger.
One file, Python standard library only, Linux.

**Rule.** A sample is released to the training buffer only if (1) the gate itself executed the verifier on it and
observed exit code 0, and (2) the verifier's false-positive rate, measured on known-wrong canaries, bounds the share of
wrong samples in the released batch. No value asserted by the caller can open the gate. The single asserted input
(`audit`) can only close it.

## Guarantee

Let the verifier accept `k` of `n` canaries (samples known to be wrong) and `m` of `N` candidates from one generator.

    eps_u = one-sided Clopper-Pearson upper bound on the false-positive rate, from k/n at level alpha
    f     = (1 - alpha) quantile of Binomial(N, eps_u)
    precision of the accepted batch >= 1 - f/m      with confidence >= 1 - 2*alpha

Assumptions, in order of how much weight they carry:

- **A1, representative canaries.** The verifier accepts a wrong generator output no more often than it accepts a canary.
  This is the load-bearing assumption and the one `audit` exists to refute.
- **A2, independent verdicts.** One sample's verdict does not depend on another's.
- **A3, deterministic verifier.** Enforced, not assumed: every sample is run `--repeats` times (default 2) and any
  disagreement is a rejection.

Under A1 and A2 the proof is two lines: `eps <= eps_u` fails with probability at most `alpha`; given that, the number of
false accepts is stochastically below `Binomial(N, eps_u)` and exceeds `f` with probability at most `alpha`.

**What the bound means for scaling.** It clears only while `eps_u * N` is small against `m`, that is, while the
verifier's false-positive rate is far below the generator's acceptance rate. A generator pushed toward harder tasks is
accepted less often, and the gate closes by itself unless the verifier is calibrated more tightly. The cost of that
calibration at zero false accepts and `alpha = 0.05`:

| target `eps_u` | 0.1 | 0.01 | 0.001 | 0.0001 |
| --- | --- | --- | --- | --- |
| clean canaries needed | 29 | 299 | 2,995 | 29,956 |

Simulated coverage (20,000 trials in each of 8 regimes, base rates 0 to 0.99) was at least 0.99 against the guaranteed
0.90. A tighter bound built from the expected number of false accepts was tried first and rejected: it covered 0.852
in the regime of a strong generator and a small batch.

## Use

    pip install .        # or run provenance_gates.py directly

    S='--suite suite/ --cmd "python3 {suite}/check.py {sample}"'
    pgate calibrate $S canaries/                           # canaries/: one known-wrong sample per entry
    pgate check     $S --generator gen-v1 out/*            # every verdict is recorded, rejections included
    pgate release   $S --generator gen-v1 --min-precision 0.99
    pgate released  $S --generator gen-v1                  # sample ids the buffer may load
    pgate audit     $S --generator gen-v1 --n 50 --wrong 0 # ground truth on 50 randomly drawn released samples
    pgate verify --head <pinned head>

A sample is a file or a directory. Its id is the SHA-256 of its sorted `(relative path, file hash)` list, so equal
bytes give equal ids and a second submission is refused as a duplicate. A suite is identified by the hash of its
directory, its command line, its timeout and its repeat count: change any of them and the calibration no longer applies.

Exit codes: `0` accepted, released, consistent or intact; `1` rejected, refused or error; `2` an audit refuted the bound.

## What happens when the bound is refuted

`audit` computes a Clopper-Pearson lower bound on the error rate of the audited samples. If it exceeds what the last
release claimed, the audit is recorded as `falsified`, every release of that generator under that suite is revoked
(`released` prints nothing), and further releases are refused until the suite is recalibrated. The audited failures
belong in the canary set: they are, by construction, the wrong samples this verifier accepts.

## Ledger

`ledger.jsonl`, one record per line: `seq`, `prev` (SHA-256 of the previous line), `ts`, `kind`
(`calibration`, `verdict`, `release`, `audit`) and the record's fields. Lines are canonical JSON per RFC 8785,
restricted to the subset on which Python's `json` output coincides with it: no floats, ASCII keys, integers below 2^53.
Rates are stored as integer parts per million. The coincidence holds by construction; it was not run against the RFC's
test vectors, which exercise floats.

`verify` re-derives the chain and catches an edit to any record except the last. The last record and truncation are
visible only against a pinned head: commit the ledger and sign the tag, or keep the head hash somewhere the writer
cannot reach, and pass it as `--head`.

## What this replaces

This repository started from a draft `provenance_gates.py` that validated the shape of a record. The differences:

| Draft | Defect | Here |
| --- | --- | --- |
| Caller passes `exit_code`, `mutation_score`, `proof_valid`, `bypass_detected` | The gate checked numbers it was handed | The gate runs the verifier and records what it observed |
| `mutation_score=None`, `proof_valid=None` pass | Missing evidence counted as a pass | No calibration, no release |
| `anchor_ratio >= 0.35` | Threshold without a derivation | Measured precision bound. The ledger only appends, so data accumulate and are never replaced |
| Diversity scores supplied as floats | Unverifiable by the gate | Removed. Exact duplicates are refused by content address |
| `sample_id` hashed the timestamp and generator | Equal content, different ids | Content address only |
| `canonical_json_sha256` of the record itself | Anyone who edits the record recomputes it | Hash chain and pinned head |
| Rejections "do not enter the ledger" | The bound needs the rejection count | Every verdict is recorded |

## Limits

- **The canary set is the trust root.** Trivial canaries give a flattering `eps_u`. The set's hash is recorded so it can
  be inspected. Build it from mutants of accepted samples and from audited failures.
- **Audit ground truth and sampling are the operator's.** The tool does not draw the audit sample.
- **No sandbox.** The verifier runs with the caller's privileges. Run the gate inside a container. Side effects are
  detected on two trees only, the sample and the suite; either one changing aborts the run with nothing recorded.
- **Repeated release attempts are sequential tests.** Each attempt is logged; the stated confidence holds per attempt.
- **A sound proof kernel gives `eps = 0` for the statement proved.** Whether the statement says what was intended is
  outside this tool.
- **One writer per ledger.** Appends are serialized with `flock`; duplicate detection is per invocation.
  `check` and `release` re-read the ledger: 20,000 records took 0.9 s to append and 0.2 s to verify on a cloud VM.
- `ts` is the writer's clock and is not evidence. POSIX only (`fcntl`).

## Tests

    python -m unittest -v

Eight tests, about 2.5 s. They cover the bounds against exact beta quantiles, coverage of the precision bound, the
full calibrate-check-release-audit-revoke path, ledger edits, truncation, verifier side effects and a flaky verifier.
A set of 21 hand-written mutants of the module is killed by the suite.

## References

- Rundgren, Jordan, Erdtman. *JSON Canonicalization Scheme (JCS)*. RFC 8785 (Informational), 2020. https://www.rfc-editor.org/rfc/rfc8785
- Clopper, Pearson. *The use of confidence or fiducial limits illustrated in the case of the binomial*. Biometrika 26(4), 1934.
  https://doi.org/10.1093/biomet/26.4.404 (not read in full; the implementation is checked against exact beta quantiles)
- Wang, Pradel, Liu. *Are "Solved Issues" in SWE-bench Really Solved Correctly?* 2025. https://doi.org/10.48550/arXiv.2503.15223
  Why exit code 0 is a verdict to be calibrated and not a proof.
- Gerstgrasser et al. *Is Model Collapse Inevitable?* 2024. https://doi.org/10.48550/arXiv.2404.01413
  Why the ledger accumulates and never replaces.

MIT License.
