# HumanEval experiment

`PROTOCOL.md` (committed before the run) and `REPORT.md` (the result) are frozen, together with the code that ran:
`tools/check_evidence.py` fails if any of them changes by one byte.

| Command | What it does | Time |
| --- | --- | --- |
| `make evidence` | regenerates `evidence/results.json` from the published evidence, replays every gate decision against the pinned ledger head, checks the frozen files | 5 s |
| `make experiment` | the whole experiment from scratch into `./run`: verified download, suite, exclusions, gate, truth labels, official evaluator, evidence, figure | about 50 min |
| Actions → experiment → Run workflow | the same on a GitHub runner; the outputs come back as an artifact | about 1 h |

The pipeline behind `make experiment` (`reproduce.sh`):

    fetch.sh      the five inputs, refused unless each SHA-256 matches the one the experiment used
    prepare.py    suite (verifier, reference, expected outputs) and the 8 programs per generator and task
    exclude.py    tasks whose reference rejects their own canonical solution (HumanEval/32)
    run.sh        the gate, exactly as pre-registered                       } in parallel
    groundtruth.py  verifier and reference on every program, outside the gate }
    official.sh   the official EvalPlus evaluator on the same programs
    export.py     evidence: truth labels, the gate's ledger, the official labels (byte-reproducible)
    analyze.py    every number of the report, from the evidence alone
    figure.py     Figure 1

A fresh run reproduces the counts of Table 1, which depend only on the programs. Canaries, and with them Table 2 and
the bounds, differ in detail: the suite identity includes the kernel and CPU, and it seeds the mutants.

`exclude.py`, `official.sh`, `export.py`, `analyze.py`, `fetch.sh` and `reproduce.sh` were written after the run to
automate steps that were first done by hand. `analyze.py` regenerates the published `results.json` exactly, which
is the test that it computes what the report states.
