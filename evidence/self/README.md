# The gate on its own tests

`tools/self_calibrate.sh` treats the statistical and identity core (`canon`, `stats`, `mutate`, `ledger`) as the
only sample, its unit tests as the verifier, and asks the gate for mutants. Every mutant the tests accept is a
canary that survived: an equivalent change, or a hole in the tests. Holes were turned into tests between rounds.

| Round | Canaries | Accepted by the tests | Timeouts |
| --- | --- | --- | --- |
| 1 | 150 | 22 | 6 |
| 2 | 150 | 12 | 8 |
| 3 | 150 | 12 | 7 |
| 4 | 200 | 11 | 10 |
| 5 | 200 | 10 | — |

The counts are not a monotone series of one experiment: the core and its tests changed between rounds, so each
round draws new mutants from a new parent. `ledger.jsonl` is round 5 (`verify --deep` passes on it; head
`657fc4546cbcd73fbcb4327bdca9222fa3ac790f2624a60fe4afa6186f3d8b69`). Its suite identity predates the last test added
to `tests/test_ledger.py`, so a fresh run gives a different identity.

Disposition of the ten survivors of round 5 (`survivors.txt`):

| Change | Disposition |
| --- | --- |
| `MAX_LINE = 65536` → `65537` | boundary of an engineering limit; the tests use the constant itself, so any value passes |
| `if at >= 0` → `if at > 0` (mutate) | equivalent: an operator token always follows its left operand, so it is never at byte 0 |
| `int(seq) >= len(recs)` → `>` (witness) | **hole**; killed by the one-record-short case added to `test_witness_sees_rollback_which_a_seal_cannot` |
| `e(n) < threshold` → `<=` (fp_upper) | equality of two 40-digit decimals at a bisection point; not reached by any test input |
| `e(mid) < threshold` → `<=`, twice | same |
| `PREC = 40` → `41` | a 41st digit does not move any pinned bound |
| `lo, hi = 0, PPB` → `1, PPB` (eps_upper) | equivalent on every input whose bound exceeds one part per billion |
| `kind != "seal" or key != id` → `and` | defence in depth: a seal by another key still fails the signature check that follows |
| `__version__` deleted | covered by `test_same_inputs_same_clock_same_ledger`, which is outside the core suite |
