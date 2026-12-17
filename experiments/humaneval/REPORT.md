# Do mutant canaries bound the errors of LLM code generators? A pre-registered test on HumanEval

## Abstract

`avag` releases verifier-accepted samples under a bound on how many of them are wrong. Its canary basis assumes
(C1) that a generator's wrong outputs pass the verifier no more often than one-edit mutants of accepted samples do.
We tested C1 and the gate's bound on 3,837 distinct programs written by three large language models (ChatGPT,
StarCoder, CodeGen-2B) for 163 HumanEval tasks. The verifier was the original HumanEval test suite, and the truth came
from HumanEval+, whose labels our sandboxed reference reproduced on 3,892 of 3,892 programs. The original tests
accepted 80, 56 and 30 wrong programs, which is 9.3%, 16.0% and 15.3% of what they accepted. The verifier's
false-accept rate rose with generator strength, from 2.8% (CodeGen-2B) through 5.6% (StarCoder) to 15.7% (ChatGPT).
Across five mutation operators, 1.7% to 10.0% of reference-confirmed wrong mutants passed. The pre-registered test of
C1 did not refute it for any generator. However, ChatGPT's rate exceeded the worst operator's point estimate
(exploratory one-sided Fisher p = 0.037), so C1 held only because the gate's bound is conservative. The gate refused
every release; its recorded bounds (330, 329, 318 wrong) held against the true counts but were 4 to 11 times too
loose. Replayed on the same batches, the reference basis cleared precision 0.90 for every generator. For a
generator that is right more often than its mutants are caught, the canary basis cannot certify a high precision at
any number of canaries; an audited reference sample can.

## 1. Question

A self-improving data loop is only as good as the verifier that filters it. `avag` measures the verifier on
mutants it manufactures and bounds the wrong samples it lets through. That bound is valid only under C1: a wrong
output of the generator must be no harder for the verifier to catch than the hardest class of mutants. C1 is an
empirical claim about real generators. This experiment measures it where the truth is known.

## 2. Method

The protocol, `PROTOCOL.md`, was committed (`9b28dfa`) before any sample reached the gate.

**Tasks and truth.** The 164 HumanEval tasks (Chen et al. 2021) from HumanEval+ v0.1.10 (Liu et al. 2023). Their
`test` field equals the original HumanEval tests for all 164 tasks. The *verifier* is the original `check` function.
The *reference* is EvalPlus differential testing against the canonical solution on the base and plus inputs, with
EvalPlus's comparison rules. Both run in the `avag` sandbox.

**Generators.** EvalPlus release v0.1.0 samples at temperature 0.8 of ChatGPT, StarCoder and CodeGen-2B. For each
generator and task, the 8 distinct programs with the smallest SHA-256 were selected.

**Gate.** One suite, one policy per generator: canary basis, minimum precision 0.90, alpha 0.05, audit alpha 0.01,
one run per sample, timeout 10 s. Every program was checked. The gate then made 1,500 canaries from accepted
programs of all generators and labelled each with the reference; 95 mutants that the reference called correct were
set aside. Then `release` and `audit --pool released` ran for each generator.

**Truth labels.** Independently of the gate, every selected program was run through the verifier and the reference
in the same sandbox. The official EvalPlus evaluator (0.3.1) was run on the same programs as a cross-check.

**Statistics.** For generator g, `r_g` is the share of wrong programs that the verifier accepts. For operator s,
`q_s` is the share of reference-confirmed wrong mutants that it accepts. Intervals are 95% Clopper–Pearson.
`eps_u` is the gate's own anytime-valid upper bound on the worst `q_s`.

## 3. Results

**Measurement validity.** The reference agreed with the official EvalPlus evaluator on 3,892 of 3,892 programs. The
gate's verdicts agreed with the independent verifier runs on 3,837 of 3,837. Twenty-two of 1,500 canary runs timed
out. The ledger (5,439 records) passed `verify --deep`.

**Table 1. Generators.** N: programs judged by the gate. A: accepted by the original tests. W: wrong by HumanEval+.

| Generator | N | A | W | wrong among accepted | `r_g` (95% CI) | gate's bound on wrong | release |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ChatGPT | 1,297 | 859 | 511 | 80 (9.3%) | 15.7% (12.6–19.1%) | 330 | refused |
| StarCoder | 1,294 | 351 | 999 | 56 (16.0%) | 5.6% (4.3–7.2%) | 329 | refused |
| CodeGen-2B | 1,246 | 196 | 1,080 | 30 (15.3%) | 2.8% (1.9–3.9%) | 318 | refused |

**Table 2. Canaries** (reference-confirmed wrong mutants only).

| Operator | accepted / run | `q_s` (95% CI) |
| --- | --- | --- |
| comparison flipped | 18 / 180 | 10.0% (6.0–15.3%) |
| constant +1 | 41 / 480 | 8.5% (6.2–11.4%) |
| arithmetic swapped | 6 / 185 | 3.2% (1.2–6.9%) |
| statement deleted | 10 / 536 | 1.9% (0.9–3.4%) |
| logic swapped | 2 / 119 | 1.7% (0.2–5.9%) |

The gate's bound on the worst operator was `eps_u` = 0.2145. Of the 1,500 canaries, 187 descended from programs that
the truth labels call wrong.

![Figure 1](fa_rates_and_bounds.png)

**Figure 1.** (a) Share of wrong programs that the original HumanEval tests accept, per model (circles), and of
reference-confirmed wrong mutants, per mutation operator (squares), with 95% Clopper–Pearson intervals. The dashed
line is the gate's anytime-valid upper bound on the worst operator's rate. (b) Wrong programs among those the tests
accepted, from the HumanEval+ labels (filled), and the gate's recorded bound for the same batch (open). n as in
Tables 1 and 2; task 32 excluded.

**Hypotheses, as pre-registered.**

- **H1 (C1 holds): not refuted** for any generator. The one-sided lower bounds of `r_g` (0.131, 0.045, 0.020) are all
  below `eps_u` = 0.2145.
- **H2 (the release bound holds): not testable.** The gate released nothing.
- **H3 (refutation is detected): not applicable**, since H2 was not refuted.

**Exploratory analyses** (not pre-registered).

- **C1 at the level of point estimates.** ChatGPT's `r_g` (80/511) exceeds the rate of every operator, including the
  worst (18/180); one-sided Fisher exact p = 0.037. The pre-registered rule did not refute C1 because `eps_u` is wide:
  it is anytime-valid and spends alpha/10 on each operator.
- **Bound validity without release.** For every generator the true number of wrong programs among the accepted (80,
  56, 30) was below the recorded bound (330, 329, 318).
- **Reference basis on the same batches.** Each accepted batch was replayed under the reference basis, with an audit
  of 400 programs, or all of them where fewer than 400 were accepted, and the first look's share of alpha = 0.05.
  Over 500 random draws, the lower bound on precision cleared 0.90 in all draws for all three generators. ChatGPT's
  median lower bound was 0.925 against a median true precision of 0.948. The bound held in 98% of draws, against a
  guarantee of at least 97%. StarCoder and CodeGen-2B, audited in full, released only verified-correct programs.

## 4. Discussion

**Stronger generators make errors that weak tests cannot see.** The verifier's false-accept rate rose sixfold from
the weakest to the strongest model. A strong model's wrong program is usually almost right; a weak model's is often
plainly broken. This is the failure mode of a self-improving loop in one number: as the generator improves, the
verifier's errors concentrate exactly where the loop's new data come from.

**One-edit mutants are a lower bar than a strong model's errors.** For ChatGPT, C1 survived only because of the
bound's width. A gate that relied on point estimates of the mutant rate would have understated the wrong samples it
released.

**The canary basis has a structural ceiling.** To certify precision π, the bound on false accepts, of order
`eps · N`, must stay below `(1 − π) · A`. That requires `eps < (1 − π) · A/N`, which is 0.066 for ChatGPT at
π = 0.90. The worst operator's rate is 0.10, so no number of canaries could release this generator's batch. The
canary basis suits verifiers that kill nearly every mutant in every operator class. Otherwise, it correctly refuses.

**The gate failed safe.** Every recorded bound was valid, nothing wrong was released, and the cost was releasing
nothing. The reference basis turns 400 labelled programs into a release with a valid bound, which is the practical
route when a reference exists.

## 5. Threats to validity

- **External validity.** The models are from 2023, and HumanEval tasks are short, single-function programs.
- **Imperfect truth.** HumanEval+ is itself incomplete, so some "correct" programs may be wrong, which biases every
  `r_g` downward.
- **Pooled canaries.** Canaries descend from accepted programs of all three generators. Those with wrong parents
  (187 of 1,500) can inherit their parent's defect, which raises `q_s` and works in C1's favour.
- **Dependence.** The 8 programs per task are not independent; the intervals treat them as if they were.
- **Exploratory results.** The Fisher test and the reference-basis replay were not pre-registered.

## 6. Deviations from the protocol

1. **HumanEval/32 was excluded.** Its canonical solution fails EvalPlus's own special oracle on 7 of 888 inputs, so
   the reference rejects the canonical answer. All 163 other canonical solutions pass both verifier and reference.
2. **The reference's whole-run limit was 9 s, not 30 s,** because `avag` gives verifier and reference one shared
   sandbox timeout (10 s). The 3,892 of 3,892 agreement with the official evaluator shows no effect on the labels.
3. **The gate refused 55 programs as duplicates** (3 StarCoder, 52 CodeGen-2B). These were byte-identical to
   programs that an earlier generator had already submitted for the same task. Per-generator statistics use the
   programs each generator had judged.

## 7. Reproduction

    export PYTHONPATH=$PWD                                      # from the repository root
    python3 experiments/humaneval/prepare.py <data> <work>      # data: the five input files listed below
    sh experiments/humaneval/run.sh <work>                      # the gate's side
    python3 experiments/humaneval/groundtruth.py <work> 2       # truth labels
    python3 experiments/humaneval/figure.py evidence/results.json fa_rates_and_bounds.png

Input SHA-256: HumanEvalPlus-v0.1.10.jsonl.gz `272720b9…f101`, HumanEval.jsonl.gz `b796127e…79ef`,
chatgpt_temp_0.8.zip `d30c99aa…68f7`, starcoder_temp_0.8.zip `ceecd255…7a47`, codegen-2b_temp_0.8.zip `04fd0965…3171`.
`evidence/` holds the truth labels, the gate's full ledger and the computed results. The run took about 50 minutes
on two CPU cores.

## References

- Chen, M., Tworek, J., et al. Evaluating large language models trained on code. 2021.
  https://doi.org/10.48550/arXiv.2107.03374 (not read in full)
- Liu, J., Xia, C. S., Wang, Y., Zhang, L. Is your code generated by ChatGPT really correct? Rigorous evaluation of
  large language models for code generation. NeurIPS 2023. https://doi.org/10.48550/arXiv.2305.01210 (not read in full)
- Statistical and mutation-testing references: `docs/guarantee.md`.
