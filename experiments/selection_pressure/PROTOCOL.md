# Pre-registered protocol: does search against a weak verifier find its holes?

Committed before any program of this experiment was labelled. Deviations go into the report, not into this file.

## Question

The research programme (`research/VERIFIABILITY.md`) asks how verification degrades as the system outgrows the
verifier. The HumanEval experiment measured one axis: a stronger generator's errors pass weak tests more often.
This experiment measures the other: optimisation pressure against a fixed verifier. A generator that draws up to k
programs and returns the first one the verifier accepts is the simplest optimiser of the verifier's verdict. Does
the share of wrong programs among what it returns grow with k?

## Materials

- Tasks: the 163 HumanEval tasks of the first experiment (HumanEval/32 excluded for the same reason).
- Generators: ChatGPT, StarCoder, CodeGen-2B, EvalPlus release v0.1.0, temperature 0.8. For each task, the samples
  with indices 0 to 31: 32 independent draws, duplicates kept, since they are part of the generator's distribution.
- Verifier V: the original HumanEval tests (`experiments/humaneval/verify.py`), run in the `avag` sandbox.
- Truth: the official EvalPlus evaluator 0.3.1 (base and plus inputs). In the first experiment our sandboxed
  reference agreed with it on 3,892 of 3,892 programs; here the official evaluator is used directly.

## Quantities

For task t, among its n = 32 draws: `a_t` pass V and are correct, `b_t` pass V and are wrong, `c_t` fail V.
Best-of-k draws k of the 32 without replacement in random order and returns the first draw that passes V, if any.
Exactly, with no simulation:

    P_t(k) = 1 − C(c_t, k) / C(n, k)                  probability that t gets an answer
    q_t    = b_t / (a_t + b_t)                         probability that the answer is wrong, given one (independent of k)
    F(k)   = Σ_t P_t(k) q_t / Σ_t P_t(k)               share of wrong answers among all answers
    G(k)   = Σ_t P_t(k) q_t / T                        tasks answered wrongly, as a share of all T tasks

for k = 1, 2, 4, 8, 16, 32.

## Hypotheses and decision rules

- **H4 (search finds the verifier's holes).** For each generator, F(32) > F(1). Held if the one-sided 95% lower
  bound of F(32) − F(1), from a paired bootstrap over tasks (10,000 resamples, seed 0), is above zero.
- **H5 (search converts unsolved tasks into wrong answers).** For each generator, G(32) > G(1) by the same rule.
- **Mechanism, stated in advance.** Because `q_t` does not depend on k, any change in F comes from which tasks get
  answered: tasks whose correct programs are rare relative to verifier-passing wrong ones enter the answered set as
  k grows. The report decomposes the change accordingly.

Each hypothesis is reported held or refuted for each generator, with numbers.
