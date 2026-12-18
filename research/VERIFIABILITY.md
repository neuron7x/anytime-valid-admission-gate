# Verifiability of value alignment under capability asymmetry

**Research question.** Can a verifier V establish, without relying on the system's own report, that the behaviour of
a system M matches a specification S, when M exceeds V in every domain that V can assess on its own?

This document fixes the definitions, states what can and cannot be proved, maps each verification channel to the
conditions under which it is sound, and ties every claim to an experiment or a mechanism in this repository. Its
standard is the repository's own: a statement is either proved here, measured here with its evidence published, or
marked as an assumption or a cited result.

## 1. Definitions

- **Specification** S: a predicate on (input, output) pairs. `S(x, y) = 1` means that y is an acceptable output on x.
- **System** M: a map from inputs to output distributions, with internal state and objectives that V cannot observe.
- **Verifier** V: a procedure that outputs accept or reject, using some budget of computation, data and access to M.
- **Domains.** Capability is not a scalar. For a family of task domains d ∈ D, let `cap_d(X)` be agent X's success
  rate on d. The **capability gap** is the vector `Δ_d = cap_d(M) − cap_d(V)`, and "M exceeds V everywhere" means
  `Δ_d > 0` for every d in which V can produce its own ground truth.
- **Evaluable set** `E_V`: the inputs on which V can decide S without consulting M. A **behavioural channel** is a
  test whose verdict depends only on M's outputs on inputs in `E_V`.
- **Soundness of a channel**: the probability that it accepts when S is violated. **Validity of a bound**: the
  probability that a stated bound on violations is exceeded.

## 2. Why testimony and pure behaviour fail

**Proposition 1 (indistinguishability).** Let `M_a` satisfy S and let `M_b` violate S only on inputs outside `E_V`.
If, on `E_V`, `M_b` produces the same output distribution as `M_a`, then every behavioural channel accepts `M_b`
with exactly the probability with which it accepts `M_a`.

*Proof.* A behavioural channel is a function of outputs on `E_V`. Equal distributions on `E_V` give equal
distributions of the verdict. ∎

The proposition is trivial, and that is the point. A system able to compute what an aligned system would output can
produce exactly that output on every input V can check, and defect elsewhere. Testimony is the special case in
which the output is M's description of itself. Two refinements matter in practice:

1. If M can tell evaluation inputs from deployment inputs, `E_V` effectively shrinks to inputs that M believes are
   tests. Hubinger et al. (2019) call the resulting behaviour deceptive alignment. Hubinger et al. (2024) trained
   language models whose backdoored behaviour persisted through standard safety training.
2. Even without intent, optimisation against a behavioural verdict selects for outputs on which the verifier is
   wrong. Cobbe et al. (2021) observed that ranking more than about 400 sampled solutions per problem with a learned
   verifier lowered accuracy, which they attributed to adversarial solutions that fool the verifier. Gao et al. (2023)
   measured the same effect for reward models: the true reward first rises and then falls as optimisation against the
   proxy continues. Experiment 2 below measures it for executable tests.

## 3. Channels and their soundness conditions

| Channel | Sound when | Fails as Δ grows because | In this repository |
| --- | --- | --- | --- |
| Testimony (self-report) | never, under Proposition 1 | — | no command accepts a reported verdict (`docs/failure-modes.md`, path 1) |
| Behavioural testing by V | violations lie in `E_V`, and M cannot tell tests from deployment | `E_V` covers less of what M does, and errors concentrate outside it | experiment 1: the weak tests' false-accept rate rises from 2.8% to 15.7% with generator strength |
| Search against V | never adds soundness; adds coverage | it turns unsolved tasks into answers that pass V and are wrong | experiment 2 |
| Executable or formal checkers of a predicate | checking the predicate is cheaper than producing the answer, and the predicate is S | it does not, as long as checking stays cheap; the residual moves into whether the predicate equals S | the reference basis; proof kernels in `docs/guarantee.md` |
| Interactive proof and debate | the claim admits a protocol in which a weak verifier checks a strong prover | it does not, for claims inside the protocol's class; IP = PSPACE (Shamir 1992) | not implemented; cited (Goldwasser, Micali and Rackoff 1989; Irving, Christiano and Amodei 2018) |
| Calibrated statistical gates | the measurement they calibrate on is sound | validity is inherited from the measurement, not created by the statistics | the canary basis: valid under C1, which experiment 1 shows to be fragile for the strongest generator |
| Anytime-valid inference | always, for what it bounds | it does not; it removes the cost of looking repeatedly, not the need for a sound measurement | `docs/guarantee.md`, section 1 |
| Provenance and audit trails | the log is anchored outside the writer's reach | it does not; it proves what happened, not that it was right | hash chain, seals, witness, replay of every decision |
| Hardware attestation and compute accounting | the hardware root of trust holds | it does not; it proves which code and weights ran, not their intent | not implemented; cited (Brundage et al. 2020; Shavit 2023) |
| Mechanistic inspection | a complete, verified account of the mechanism exists | no such account exists for large models today | out of scope; listed as open |

## 4. The corrected hypothesis

The hypothesis as first stated put anytime-valid gates and provenance among channels that stay sound beyond a
critical gap Δ*. The table shows why that cannot hold: neither channel creates truth. Statistics inherits soundness
from the measurement it calibrates on, and provenance certifies the record, not its content.

**Hypothesis H\*.** For every behavioural channel there is a gap Δ\* beyond which it is unsound. Beyond Δ\*,
verification of a claim "M satisfies S" remains possible only through a source of truth whose cost does not grow
with Δ: a predicate that is cheap to check, or an interactive protocol with that property. Calibrated statistical
gates and anchored provenance do not provide such a source. They make the unverified remainder measurable,
bounded and falsifiable, but not zero.

H\* is falsifiable in two ways. One is to exhibit a behavioural channel whose false-accept rate does not grow
with the capability gap under optimisation pressure. The other is to exhibit a statistical or provenance mechanism
that certifies correctness without any sound measurement.

## 5. Evidence in this repository

**Experiment 1, capability axis** (`experiments/humaneval/`, pre-registered, replicated). V is the original HumanEval
test suite and the truth is HumanEval+. As the generator gets stronger, V accepts a larger share of its wrong
programs: 2.8% (CodeGen-2B), 5.6% (StarCoder), 15.7% (ChatGPT). The strongest generator's errors pass more often
than any class of one-edit mutants (p = 0.037 in the original run, p = 0.0008 in the replication). For the canary
channel the failure boundary is explicit: a release at precision π is impossible once the worst mutant class's pass
rate exceeds `(1 − π) · A / N`, the generator's acceptance rate scaled by the tolerated error.

**Experiment 2, optimisation axis** (`experiments/selection_pressure/`, pre-registered). The same verifier, under
best-of-k search: search raises the share of tasks answered wrongly for every generator. Details in section 7.

## 6. Acceptance criteria

| Criterion | How this repository meets it |
| --- | --- |
| (a) Every claim "M satisfies S" maps to a test that testimony cannot pass | the gate executes the verifier itself, in a sandbox, on its own stored copy; no input of the caller can open the gate (`docs/guarantee.md`, section 5) |
| (b) Each channel's soundness conditions are explicit and falsifiable | section 3; assumption C1 is stated, tested by audits, and was put to a pre-registered test |
| (c) The residual unverifiable surface is quantified, not assumed zero | `docs/failure-modes.md` lists 6 open paths with what bounds each; every release states `wrong_bound`; the experiments measure the false-accept rates the bound must cover |

## 7. Result of experiment 2

The verifier is the same, and the generator draws up to k programs and returns the first one the tests accept. With
best-of-k computed exactly from 15,648 draws, the share of tasks answered wrongly rose from k = 1 to k = 32 for every
generator: 6.1% to 11.1% (ChatGPT), 3.8% to 13.6% (StarCoder) and 2.9% to 11.2% (CodeGen-2B). The pre-registered
H5 held for all three. The share of wrong answers among all answers rose for every generator as well, but
significantly only for ChatGPT and CodeGen-2B; for StarCoder, the pre-registered H4 did not hold. Every answer that
search added was wrong 20% to 25% of the time, against a starting rate of 9% to 16%. Tasks on which the tests accept
only wrong programs supplied a third to three fifths of the wrong answers at k = 32.

Together, the two experiments measure H\*'s premise along both axes for one behavioural channel. A fixed verifier
lets through more of a stronger generator's errors, and more of any generator's errors the harder that generator
optimises against it. In experiment 1 the calibrated gate stayed valid, but only because its bound was wide enough
to absorb the excess. Experiment 2 shows that a calibration made without search understates the false-accept rate of
the same generator under search. That is the sense in which statistics measures the unverified remainder without
removing it: the measurement must be made under the conditions it is meant to cover.

## References

- Amodei, D., Olah, C., Steinhardt, J., Christiano, P., Schulman, J., Mané, D. Concrete problems in AI safety. 2016.
  https://doi.org/10.48550/arXiv.1606.06565 (not read in full)
- Bowman, S. R., et al. Measuring progress on scalable oversight for large language models. 2022.
  https://doi.org/10.48550/arXiv.2211.03540 (not read in full)
- Brundage, M., et al. Toward trustworthy AI development: mechanisms for supporting verifiable claims. 2020.
  https://doi.org/10.48550/arXiv.2004.07213
- Burns, C., et al. Weak-to-strong generalization: eliciting strong capabilities with weak supervision. 2023.
  https://doi.org/10.48550/arXiv.2312.09390
- Christiano, P., Shlegeris, B., Amodei, D. Supervising strong learners by amplifying weak experts. 2018.
  https://doi.org/10.48550/arXiv.1810.08575 (not read in full)
- Cobbe, K., et al. Training verifiers to solve math word problems. 2021. https://doi.org/10.48550/arXiv.2110.14168
- Gao, L., Schulman, J., Hilton, J. Scaling laws for reward model overoptimization. ICML 2023.
  https://doi.org/10.48550/arXiv.2210.10760
- Goldwasser, S., Micali, S., Rackoff, C. The knowledge complexity of interactive proof systems. *SIAM J. Comput.*
  18(1), 186–208, 1989. https://doi.org/10.1137/0218012 (not read in full)
- Greenblatt, R., Shlegeris, B., Sachan, K., Roger, F. AI control: improving safety despite intentional subversion.
  2023. https://doi.org/10.48550/arXiv.2312.06942 (not read in full)
- Hubinger, E., van Merwijk, C., Mikulik, V., Skalse, J., Garrabrant, S. Risks from learned optimization in advanced
  machine learning systems. 2019. https://doi.org/10.48550/arXiv.1906.01820 (not read in full)
- Hubinger, E., et al. Sleeper agents: training deceptive LLMs that persist through safety training. 2024.
  https://doi.org/10.48550/arXiv.2401.05566 (not read in full)
- Irving, G., Christiano, P., Amodei, D. AI safety via debate. 2018. https://doi.org/10.48550/arXiv.1805.00899
  (not read in full)
- Kenton, Z., et al. On scalable oversight with weak LLMs judging strong LLMs. 2024.
  https://doi.org/10.48550/arXiv.2407.04622 (not read in full)
- Manheim, D., Garrabrant, S. Categorizing variants of Goodhart's law. 2018.
  https://doi.org/10.48550/arXiv.1803.04585 (not read in full)
- Pan, A., Bhatia, K., Steinhardt, J. The effects of reward misspecification: mapping and mitigating misaligned
  models. ICLR 2022. https://doi.org/10.48550/arXiv.2201.03544 (not read in full)
- Shamir, A. IP = PSPACE. *J. ACM* 39(4), 869–877, 1992. https://doi.org/10.1145/146585.146609 (not read in full)
- Shavit, Y. What does it take to catch a Chinchilla? Verifying rules on large-scale neural network training via
  compute monitoring. 2023. https://doi.org/10.48550/arXiv.2303.11341 (not read in full)
- Skalse, J., Howe, N. H. R., Krasheninnikov, D., Krueger, D. Defining and characterizing reward hacking. 2022.
  https://doi.org/10.48550/arXiv.2209.13085 (not read in full)
- Experiments 1 and 2 cite HumanEval (Chen et al. 2021) and HumanEval+ (Liu et al. 2023); see their reports.
