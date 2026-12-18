# Search against a weak verifier finds its holes: a pre-registered measurement on HumanEval

## Abstract

A generator that draws up to k programs and returns the first one a verifier accepts optimises the verifier's
verdict. We measured what this does when the verifier is the original HumanEval test suite and the truth comes from
the official EvalPlus evaluator. The data were 15,648 draws (32 per task, 163 tasks) from ChatGPT, StarCoder and
CodeGen-2B, with best-of-k computed exactly from per-task counts. From k = 1 to k = 32, the share of tasks that
received a wrong answer accepted by the tests rose for every generator: 6.1% to 11.1% (ChatGPT), 3.8% to 13.6%
(StarCoder) and 2.9% to 11.2% (CodeGen-2B). H5 held for all three. The share of wrong answers among all answers rose
from 8.9% to 11.9%, from 15.3% to 19.3% and from 16.0% to 22.1%. H4 held for ChatGPT and CodeGen-2B but not for
StarCoder, whose bootstrap lower bound (−0.6 points) included zero. Every answer that search added was wrong 20% to
25% of the time, against a baseline of 9% to 16% wrong. Tasks on which the tests accept only wrong programs (6, 11
and 11 of 163) supplied a third to three fifths of all wrong answers at k = 32.

## 1. Question and design

The protocol, `PROTOCOL.md`, was committed (`2ecb269`) before any program was labelled. For task t, among its 32
draws, `a_t` pass the tests and are correct, `b_t` pass and are wrong, `c_t` fail. Best-of-k answers task t with
probability `P_t(k) = 1 − C(c_t, k)/C(32, k)`. Given an answer, it is wrong with probability `q_t = b_t/(a_t + b_t)`,
whatever k is; `experiments/selection_pressure/test_analyze.py` checks both by exhaustive enumeration of draw
orders. The pre-registered quantities are `F(k)`, the share of wrong answers among answers, and `G(k)`, the share of
all tasks answered wrongly. The decision rule is a one-sided 95% paired bootstrap over tasks (10,000 resamples,
seed 0) on the change from k = 1 to k = 32.

The verifier ran in the `avag` sandbox (`experiments/humaneval/verify.py`). The truth is the official EvalPlus
evaluator 0.3.1 on base and plus inputs; in the first experiment our sandboxed reference agreed with it on 3,892 of
3,892 programs. Of the 13,085 distinct programs, 4,207 passed the tests and 3,681 were correct.

## 2. Results

**Table 1.** Exact best-of-k. F: wrong among answers. G: tasks answered wrongly. Solved: tasks answered correctly.

| Generator | k | F | G | answered | solved |
| --- | --- | --- | --- | --- | --- |
| ChatGPT | 1 | 8.9% | 6.1% | 68.5% | 62.4% |
| | 32 | 11.9% | 11.1% | 93.3% | 82.2% |
| StarCoder | 1 | 15.3% | 3.8% | 24.9% | 21.1% |
| | 32 | 19.3% | 13.6% | 70.6% | 57.0% |
| CodeGen-2B | 1 | 16.0% | 2.9% | 18.3% | 15.4% |
| | 32 | 22.1% | 11.2% | 50.9% | 39.7% |

![Figure 1](selection_pressure.png)

**Figure 1.** Best-of-k against the original HumanEval tests, k = 1 to 32, computed exactly from 32 draws per task on
163 tasks. (a) Share of returned programs that are wrong according to the official EvalPlus evaluator. (b) Share of
all tasks that receive a correct answer (dashed, open markers) or a wrong one that passes the tests (solid).

**Hypotheses, as pre-registered.**

| Generator | H4: F(32) > F(1) | H5: G(32) > G(1) |
| --- | --- | --- |
| ChatGPT | **held**: +3.0 points, lower bound +1.2 | **held**: +5.0 points, lower bound +3.0 |
| StarCoder | **not held**: +3.9 points, lower bound −0.6 | **held**: +9.8 points, lower bound +6.7 |
| CodeGen-2B | **held**: +6.0 points, lower bound +0.3 | **held**: +8.3 points, lower bound +5.4 |

**Mechanism, as stated in advance.** Since `q_t` does not change with k, every change in F comes from which tasks
get answered. The decomposition bears this out. "Hole" tasks are those whose 32 draws include programs that pass the
tests but none that is correct: 6 for ChatGPT, 11 for StarCoder and 11 for CodeGen-2B. At k = 1 they supply 2.8 of
9.9, 1.0 of 6.2 and 1.4 of 4.8 expected wrong answers. At k = 32 they supply 6.0 of 18.1, 11.0 of 22.2 and 11.0 of
18.3.

**Exploratory observations** (not pre-registered).

- The answers that search adds are worse than the answers it starts from. From k = 1 to k = 32, ChatGPT gains 19.8
  points of correct answers and 5.0 of wrong ones, so 20% of its added answers are wrong, against 8.9% at k = 1.
  The same share is 21% for StarCoder (15.3% at k = 1) and 25% for CodeGen-2B (16.0%).
- At k = 32 all three generators answer 11% to 14% of all tasks wrongly, despite starting from 3% to 6% wrong and
  despite very different abilities.

## 3. Discussion

Optimising a verifier's verdict does not make any single answer worse: the chance that the first accepted program
is wrong is fixed per task. What search changes is where answers come from. It turns tasks the generator cannot solve
into tasks it answers, and on some of them the only programs the verifier accepts are wrong. The verifier's holes
are thus found by the optimiser, not by an adversary. This is the effect that Cobbe et al. (2021) reported for
learned verifiers at large N and Gao et al. (2023) for reward models. Here it is measured for executable tests,
exactly, with no learned component.

For verification under capability asymmetry (`research/VERIFIABILITY.md`), this is the second axis of the same
failure. Experiment 1 showed that a fixed verifier is fooled more often by a stronger generator. This experiment
shows that a fixed generator fools a fixed verifier more often the harder it searches. Both raise the false-accept
rate that a gate must bound, and neither is visible to the verifier itself.

The practical consequence for `avag`: the bound on wrong releases has to be calibrated under the same search budget
that produces the candidates. A calibration made at k = 1 understates the false-accept rate of a generator run at
k = 32.

## 4. Threats to validity

- **Truth from the official evaluator.** HumanEval+ is incomplete, so some "correct" programs are wrong and every
  wrong share is a lower bound.
- **32 draws per task.** Search beyond k = 32 is not measured. "Hole" status depends on the 32 draws.
- **Bootstrap over 163 tasks.** The bootstrap treats tasks as exchangeable, and StarCoder's H4 result is close to the
  decision boundary.
- **Old generators.** The models are from 2023.

## 5. Deviations from the protocol

1. The official evaluator refuses an input file that lacks any of the 164 tasks. HumanEval/32, excluded as in the
   first experiment, was given a placeholder program whose label is never read (`label.py`).

## 6. Reproduction

    make selection          # from scratch: verified inputs, labels, analysis, figure (about an hour on two cores)
    make evidence           # regenerates results.json from the evidence and tests the closed form by enumeration

`evidence/` holds every draw (`draws.jsonl.gz`), every program's two labels (`labels.jsonl.gz`) and the computed
results.

## References

- Cobbe, K., et al. Training verifiers to solve math word problems. 2021. https://doi.org/10.48550/arXiv.2110.14168
- Gao, L., Schulman, J., Hilton, J. Scaling laws for reward model overoptimization. ICML 2023.
  https://doi.org/10.48550/arXiv.2210.10760
- Chen, M., et al. Evaluating large language models trained on code. 2021. https://doi.org/10.48550/arXiv.2107.03374
  (not read in full)
- Liu, J., Xia, C. S., Wang, Y., Zhang, L. Is your code generated by ChatGPT really correct? NeurIPS 2023.
  https://doi.org/10.48550/arXiv.2305.01210 (not read in full)
