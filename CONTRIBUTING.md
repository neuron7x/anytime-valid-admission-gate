# Contributing

`main` is protected (`.github/rulesets/main.json`, applied by `tools/github_setup.sh`). A change reaches it only by
pull request, squashed or rebased, up to date with `main`, with every check below passing.

| Check | Fails when |
| --- | --- |
| `lint` | an undefined name, an unused import, a known bug pattern or a syntax error appears |
| `test (3.10)` to `test (3.13)` | a unit, statistical, sandbox or end-to-end test fails on any supported Python |
| `safeguards` | a safeguard listed in `tools/mutants.py` can be removed without its test noticing |
| `package` | the installed package cannot run the documented story to its refutation |
| `evidence` | a published experiment's frozen files, ledger, decisions or reported numbers no longer agree, or the best-of-k closed form disagrees with enumeration |
| `coverage` | branch coverage of `avag` falls below the pinned floor in `pyproject.toml` |
| `codeql` | static security analysis finds an issue; high or critical alerts also block the merge |

`make check` runs every gate but CodeQL locally, with the same verdicts; `make fast` skips the safeguard harness.

Four rules carry the project:

1. **A new safeguard comes with its test and its line in `tools/mutants.py`.** A guard that nothing notices removing
   is decoration.
2. **A bound changes only with an exact check.** `tests/test_stats.py` checks exact probabilities and pinned values,
   not simulations.
3. **Experiments are pre-registered.** The protocol is committed before the data is run; a finished experiment's
   protocol, code and evidence are never edited. `tools/check_evidence.py` enforces the evidence.
4. **Decisions stay integer functions of the ledger.** No float in a decision, no clock in a decision.
