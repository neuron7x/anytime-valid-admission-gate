# Replication, 2026-12-18

`make experiment` from scratch, on a different machine state and clock than the original run (2026-12-15). Every
step ran through the committed pipeline (`reproduce.sh`); total time 30 minutes on two cores.

| | Original | Replication |
| --- | --- | --- |
| Reference vs official EvalPlus | 3,892 / 3,892 | 3,892 / 3,892 |
| Gate verdicts vs independent runs | 0 mismatches | 0 mismatches |
| Table 1 counts (N, A, W, wrong among accepted) | — | identical for all three generators |
| `r_g`: ChatGPT, StarCoder, CodeGen-2B | 15.7%, 5.6%, 2.8% | 15.7%, 5.6%, 2.8% |
| Worst mutant operator | comparison flipped, 18/180 (10.0%) | constant +1, 42/473 (8.9%) |
| Gate's bound on the worst operator `eps_u` | 0.2145 | 0.1842 |
| Recorded bounds (true wrong: 80, 56, 30) | 330, 329, 318 | 288, 287, 277 |
| Releases | none | none |
| H1 (pre-registered) | not refuted | not refuted |
| ChatGPT vs worst operator, one-sided Fisher (exploratory) | p = 0.037 | p = 0.0008 |

The programs and their labels replicate exactly. The canaries are new: they are seeded by the ledger's history,
which differs between runs. Every pre-registered outcome replicated, and every recorded bound held. In the
replication, ChatGPT's wrong programs again passed the tests more often than any class of mutants, now with
p = 0.0008 against the worst operator. The `fisher_p` in `results.json` (0.0047) compares against "comparison
flipped", the operator that `analyze.py` names, as in the original analysis.

Ledger head `73f2ba9588ac2d6ff4bafd921ce1d16d811d61c6baadd7c42f5c840389844c32` (5,443 records); `avag verify --head` passes on it.
