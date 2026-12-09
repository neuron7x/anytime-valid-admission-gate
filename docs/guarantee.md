# What the gate guarantees, and why

This document states each guarantee as a theorem, lists the assumptions it needs, proves it, and reports the
numerical checks that were run against the implementation. Nothing here depends on trusting a citation: the one
probabilistic tool used, Ville's inequality, is proved in section 1.

Notation. A *pair* is one generator under one suite (a verifier with everything measurable about how it runs).
`N` is the number of candidates of the pair that the verifier has judged, `m` the number it accepted. A sample is
*wrong* if the reference would reject it. `alpha` is the pair's error budget, fixed in its policy before its first
verdict. All rates are stored as integers in parts per billion.

## 1. The tool: Ville's inequality

**Claim.** Let `M_0 = 1, M_1, M_2, ...` be a nonnegative supermartingale. Then for every `c > 0`,
`P(M_n >= c for some n) <= 1/c`.

**Proof.** Let `T` be the first `n` with `M_n >= c`. A stopped supermartingale is a supermartingale, so
`E[M_min(T,n)] <= 1` for every `n`. On the event `T <= n` the stopped value is at least `c`, and it is never
negative, hence `c * P(T <= n) <= 1`. Let `n` grow. ∎

The consequence used throughout: a bound derived from `M_n < 1/alpha` holds *at every time simultaneously* with
probability at least `1 - alpha`. It may be inspected after every observation, and a decision may be taken at any
data-dependent moment, without paying again. A fixed-sample confidence bound does not have this property (section 6).

A finite average of nonnegative supermartingales that start at 1 is again one, because expectation is linear. Both
processes below are such averages over the grid `Λ = {2^-8, 2^-7, ..., 2^3}`.

## 2. Canary basis

The verifier's false-accept rate is measured on *canaries*: one-edit mutants of samples the verifier accepted
(`avag/mutate.py`). Five operators give five strata.

**Assumptions.**

- **C1, dominance.** Conditionally on everything recorded before it, a wrong candidate of this generator is accepted
  with probability at most `eps`, where `eps` is the largest canary acceptance probability over the strata that have
  canaries. The generator may adapt to the past in any way; only this conditional bound is assumed.
- **C2, stationarity.** Within a stratum, each canary is accepted with the same conditional probability.
- **C3, informative verifier** (needed only for canaries not confirmed by a reference). The verifier accepts a
  mutant that is in fact correct at least as often as one that is wrong. Under C3, counting every unconfirmed mutant
  as wrong can only raise the measured rate. If `e_a` equivalent mutants are among the `k` accepted and `e_r` among
  the `n - k` rejected, the true rate is `(k - e_a)/(n - e_a - e_r)`, and `k/n` is at least that exactly when
  `e_a/k >= e_r/(n - k)`.

When calibration runs with a reference (`calibrate --oracle-cmd`), every mutant is labelled by it, mutants it calls
correct are set aside, and C3 is not needed.

**Theorem 1.** Under C1 and C2 (and C3 for unconfirmed canaries), with probability at least `1 - alpha`,
simultaneously at every moment of the pair's history, the number of wrong samples among the `m` accepted is at most

    f = fp_upper(N, eps_u, alpha/2),      eps_u = max over strata of eps_upper(k_s, n_s, alpha/10)

so after removing the `w` samples that audits have already labelled wrong, the precision of what remains is at least
`1 - (f - w)/(m - w)`.

**Proof.** *Rate.* Fix a stratum with true rate `q` and a candidate value `p <= q`. For `λ > 0`,
`E[exp(-λ X)] = 1 - q(1 - e^-λ) <= 1 - p(1 - e^-λ)`, so `exp(-λ k_n) / (1 - p(1 - e^-λ))^n` is a nonnegative
supermartingale started at 1; letting `λ → ∞` gives `1{k_n = 0} (1 - p)^-n`, which is one as well. `eps_upper`
averages these (weight 1/2 on the limit, 1/2 spread over `Λ`) and returns the smallest `p` at which the average
reaches `1/a`. If the true rate ever exceeded the returned bound, the process at `p = q` would have reached `1/a`;
by Ville that has probability at most `a`. With `a = alpha/10` and five strata, all rate bounds hold forever with
probability at least `1 - alpha/2`.

*Count.* Let `X_i = 1` if candidate `i` is wrong and accepted, `S_N` their sum. By C1,
`E[exp(λ X_i) | past] <= 1 + eps(e^λ - 1)`, so `exp(λ S_N) / (1 + eps(e^λ - 1))^N` is a nonnegative supermartingale
started at 1 for each `λ > 0`, and so is its average over `Λ`. `fp_upper` returns the largest `s` at which that
average stays below `2/alpha`; by Ville, `S_N` exceeds it at some `N` with probability at most `alpha/2`. Replacing
`eps` by a larger `eps_u` only shrinks the process, so the bound stays valid on the event of the first part.
The two failure events have total probability at most `alpha`. ∎

**What the theorem implies for scaling.** `f` is of order `eps_u * N`. The bound clears only while the verifier's
false-accept rate is far below the generator's acceptance rate `m/N`. A generator pushed to harder tasks is accepted
less often, and the gate closes by itself unless the verifier is calibrated more tightly.

**Why strata.** A pooled rate can be diluted: mutants that break syntax are rejected by any verifier and would
average away the hard ones. Taking the worst stratum makes C1 the weakest assumption of its kind.

**Why C1 cannot be removed.** A verifier's verdicts carry no information about the samples on which it is wrong;
that information has to enter from outside. The gate therefore treats C1 as a hypothesis under test (section 4)
and offers a basis that does not need it (section 3).

## 3. Reference basis

For each pending batch the gate commits a `draw` record, takes the hash of that record as seed, and audits the `n`
samples of the batch whose `SHA-256(seed, id)` sorts first. A reference labels them: either a command the gate runs
in the sandbox (`--oracle-cmd`), or a labels file that must cover exactly the drawn ids.

**Assumptions.**

- **R1.** The reference labels correctly.
- **R2.** The draw is uniform: the seed was not chosen with knowledge of which samples are wrong, and SHA-256
  behaves as a random function of its input.

**Theorem 2.** Let the batch hold `B` samples, `W` of them wrong, and let the audit find `w`. With the look's share
`a_j = alpha * 6 / (π² j²)`, where `j` counts every audit of pending samples of the pair, used for a release or not,

    P( W - w > hyper_upper(w, B, n, a_j) - w ) <= a_j ,

and the events for all looks together have probability at most `alpha`. The released batch is the `B - w` samples
not found wrong, and its precision is at least `1 - (hyper_upper - w)/(B - w)`.

**Proof.** Under R2 the number found, `X`, is hypergeometric. `hyper_upper(w, ·)` is the largest `W'` with
`P(X <= w | W') > a_j`. `P(X <= x | W')` falls as `W'` grows, so `hyper_upper(X) < W` forces
`P(X' <= X | W) <= a_j`, an event of probability at most `a_j` under the true `W`. The shares sum to at most
`alpha` because `Σ 1/j² = π²/6`. No assumption is made about how the batch was produced or when the operator chose
to look: the only randomness is the draw. ∎

A census (`n = B`) gives `hyper_upper = w` exactly: every wrong sample is found and removed.

## 4. Refutation

An audit of *released* samples is a test of the bound the gate itself claimed.

**Theorem 3.** Suppose the claim "at most `c` of the `r` released samples are wrong" is true. Under R1 and R2 an
audit that finds `w` wrong among `n` drawn is declared a refutation only if `P(X >= w)` under `c` wrong is at most the
audit's share of `audit_alpha`; over all audits of the pair a true claim is declared refuted with probability at most
`audit_alpha`. Finding more wrong samples than the claim allows refutes it with certainty.

A refutation is terminal. The pair is closed, everything it released is revoked, and no recalibration reopens it:
a refuted hypothesis is not repaired with a new parameter. The samples the audit found wrong stay excluded from every
future release whether or not the audit refutes anything.

A downstream report (`avag report`) is the second way to close a pair: a measurement above a limit registered in the
policy revokes the pair's releases. The gate cannot verify such a measurement, which is why it can only close.

## 5. What each input can do

| Input | Measured or asserted | Can open the gate | Can close it |
| --- | --- | --- | --- |
| Verifier exit code | measured: the gate runs it, sandboxed, on its own stored copy of the sample | with a bound | yes |
| Canary verdicts | measured: the gate generates and runs the mutants | with a bound | yes |
| Reference command | measured: the gate runs it in the same sandbox | under the reference basis | yes |
| Labels file | asserted, but bound to exactly the drawn ids and recorded by hash | under the reference basis | yes |
| Policy | asserted once, before the first verdict; immutable | sets the bar | — |
| Downstream report | asserted | no | yes |

The one asserted input that can open the gate is a human labelling under the reference basis. That is where
ground truth enters; no arrangement of the gate can make it unnecessary.

## 6. Numerical evidence

All runs below were made against this implementation (or a float mirror checked against it) on 2026-12-05.

**Fixed-sample bounds fail under monitoring; the e-processes do not.** Probability that a bound at nominal level
0.025 is violated at *any* time up to 20,000 observations (4,000 paths per row):

| rate | rate bound: this gate | rate bound: Clopper–Pearson | count bound: this gate | count bound: binomial quantile |
| --- | --- | --- | --- | --- |
| 0.001 | 0.0155 | 0.0970 | 0.0050 | 0.1727 |
| 0.01 | 0.0195 | 0.1975 | 0.0065 | 0.2347 |
| 0.1 | 0.0215 | 0.2807 | 0.0085 | 0.3008 |

**The price of anytime validity.**

| canaries accepted / run | this gate | Clopper–Pearson (one look only) | ratio |
| --- | --- | --- | --- |
| 0 / 300 | 0.013781 | 0.012221 | 1.13 |
| 0 / 3,000 | 0.001387 | 0.001229 | 1.13 |
| 3 / 3,000 | 0.004700 | 0.002920 | 1.61 |
| 30 / 3,000 | 0.018215 | 0.014245 | 1.28 |
| 300 / 3,000 | 0.121172 | 0.111295 | 1.09 |

| candidates, rate | false accepts at most: this gate | binomial quantile (one look only) | mean |
| --- | --- | --- | --- |
| 200, 0.01 | 8 | 5 | 2 |
| 20,000, 0.01 | 250 | 228 | 200 |
| 200,000, 0.01 | 2,158 | 2,088 | 2,000 |
| 1,000,000, 0.01 | 10,347 | 10,195 | 10,000 |

**End to end.** Canary basis, five strata, bound checked at every 100th candidate up to 3,000, 300 runs per setting:
no violation observed in either setting (guarantee: at most 0.05). Reference basis, six successive looks at batches
of 300 with 15 wrong and audits of 60, 4,000 runs: no violation observed (guarantee: at most 0.05). Both bounds are
conservative by construction (union bounds, worst stratum).

**Exact checks in the test suite** (`tests/test_stats.py`). These do not simulate. They propagate the full
probability distribution through time and add up the mass of every path on which a bound is ever violated:
the count bound over 300 steps and the rate bound over 100 steps, each required to stay at or below 0.025 and above
zero; the hypergeometric bound's miss probability by enumeration; the first share of the budget by hand.

**A proposal that was tested and rejected.** Replacing the exact binomial machinery with an empirical-Bernstein
bound (Maurer and Pontil 2009, Theorem 4) was proposed as a tightening. For Bernoulli observations the variance is a
function of the mean, so nothing is gained from estimating it; on a grid of 21 `(k, n)` pairs the empirical-Bernstein
upper bound was looser than Clopper–Pearson every time, by factors from 1.02 to 2.80.

## 7. Determinism

- Decisions are integer functions of integers. Transcendental arithmetic uses only `Decimal.exp` and `Decimal.ln`
  at 40 digits, which are correctly rounded; the hypergeometric bounds are exact integer arithmetic.
- Records are canonical JSON (RFC 8785, on the float-free subset where Python's `json` coincides with it).
- Mutation sites and audit draws come from SHA-256 in counter mode, seeded by record hashes.
- With `SOURCE_DATE_EPOCH` set, two runs on the same inputs and platform produce byte-identical ledgers
  (`test_same_inputs_same_clock_same_ledger`).
- `avag verify` recomputes every release and audit decision from the records before it; `--deep` also re-hashes
  every stored object and regenerates every canary from its record.

## References

The methods are implemented from their standard statements and validated by the checks above.

- Ville, J. *Étude critique de la notion de collectif.* Gauthier-Villars, 1939. (not read in full)
- Robbins, H. Statistical methods related to the law of the iterated logarithm. *Ann. Math. Statist.* 41(5), 1970.
  https://doi.org/10.1214/aoms/1177696786 (not read in full)
- Howard, S. R., Ramdas, A., McAuliffe, J., Sekhon, J. Time-uniform, nonparametric, nonasymptotic confidence
  sequences. *Ann. Statist.* 49(2), 2021. https://doi.org/10.1214/20-AOS1991 (not read in full)
- Ramdas, A., Grünwald, P., Vovk, V., Shafer, G. Game-theoretic statistics and safe anytime-valid inference.
  *Statist. Sci.* 38(4), 2023. https://doi.org/10.1214/23-STS894 (not read in full)
- Clopper, C. J., Pearson, E. S. The use of confidence or fiducial limits illustrated in the case of the binomial.
  *Biometrika* 26(4), 1934. https://doi.org/10.1093/biomet/26.4.404 (not read in full)
- Maurer, A., Pontil, M. Empirical Bernstein bounds and sample variance penalization. 2009.
  https://doi.org/10.48550/arXiv.0907.3740 (not read in full)
- DeMillo, R. A., Lipton, R. J., Sayward, F. G. Hints on test data selection: help for the practicing programmer.
  *Computer* 11(4), 1978. https://doi.org/10.1109/C-M.1978.218136 (not read in full)
- Jia, Y., Harman, M. An analysis and survey of the development of mutation testing. *IEEE Trans. Softw. Eng.*
  37(5), 2011. https://doi.org/10.1109/TSE.2010.62 (not read in full)
- Rundgren, A., Jordan, B., Erdtman, S. JSON Canonicalization Scheme (JCS). RFC 8785, 2020.
  https://doi.org/10.17487/RFC8785
