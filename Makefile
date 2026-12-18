# One entry point. `make` lists the targets.
.DEFAULT_GOAL := help
PY ?= python3
export PYTHONPATH := $(CURDIR)
export PYTHONDONTWRITEBYTECODE := 1

help:  ## list the targets
	@awk -F':.*## ' '/^[a-z-]+:.*## /{printf "  \033[1m%-11s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

check:  ## every local CI gate with a verdict table (about 12 minutes)
	@sh tools/ci_local.sh

fast:  ## the same without the safeguard harness (about 2 minutes)
	@sh tools/ci_local.sh --fast

test:  ## the 50 tests
	$(PY) -m unittest discover -s tests

lint:  ## defect rules only
	ruff check .

safeguards:  ## remove each of the 47 safeguards and require that its test notices
	$(PY) tools/mutants.py

demo:  ## the gate admits a drifting generator, an audit refutes it, the pair is closed (about a minute)
	@sh examples/claims/demo.sh

evidence:  ## re-derive both published experiments from their evidence, and test the best-of-k formulas
	$(PY) tools/check_evidence.py
	$(PY) -m unittest discover -s experiments/selection_pressure -p 'test_*.py'

experiment:  ## reproduce the HumanEval experiment from scratch into ./run (about 50 minutes)
	sh experiments/humaneval/reproduce.sh run

selection:  ## reproduce the selection-pressure experiment from scratch into ./run-selection (about an hour)
	sh experiments/selection_pressure/reproduce.sh run-selection

selfcal:  ## let the gate measure its own unit tests (about 15 minutes)
	sh tools/self_calibrate.sh evidence/self-new

install:  ## install the avag command
	$(PY) -m pip install .

dist:  ## build the wheel and the source archive into dist/
	$(PY) -m pip install --quiet build==1.6.1 && $(PY) -m build

github:  ## apply the merge policy and security settings on GitHub (needs gh and admin rights)
	sh tools/github_setup.sh

clean:  ## remove build output and caches
	rm -rf build dist *.egg-info run run-selection evidence/self-new
	find . -name __pycache__ -prune -exec rm -rf {} +

.PHONY: help check fast test lint safeguards demo evidence experiment selection selfcal install dist github clean
