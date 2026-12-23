# slacheck: reproducibility and quality targets.
# No Datadog credentials required. Thin wrappers over the scripts and the
# CLI so the study's numbers, figures, and checks are one command each. See docs/paper_mapping.md.

PY ?= python

.PHONY: help check test lint types eval bench bench-tools bench-data bench-faultree bench-extended dist docs showcase figures reproduce

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "} {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

check: lint types test  ## Lint + type-check + tests (the full quality gate)

test:  ## Run the offline test suite (live tests skipped by default)
	pytest

lint:  ## Ruff lint
	ruff check .

types:  ## mypy type-check
	mypy

eval:  ## Print the fault-detection table as LaTeX, regenerated from the code
	$(PY) -m slacheck.cli eval --both --latex

bench:  ## Compare topology checks and any installed reference tools
	$(PY) -m scripts.bench

bench-tools:  ## Download and verify pinned reference binaries for Linux x86-64
	$(PY) -m scripts.bench_tools

bench-data:  ## Extract the public call graphs (downloads two Alibaba trace files, 385 MB)
	$(PY) -m scripts.public_topologies --alibaba

bench-faultree:  ## Compare with the faultree fault tree tool (installs it)
	$(PY) -m pip install faultree==0.4.0
	$(PY) -m scripts.bench_faultree

bench-extended:  ## Public call graphs, joint repair and common-cause results
	$(PY) -m scripts.bench_extended

dist:  ## Build the sdist and wheel, check metadata, install the wheel in a clean venv
	bash scripts/release_check.sh

docs:  ## Build the documentation with link checks
	$(PY) -m mkdocs build --strict

showcase:  ## Rebuild showcase media and results
	bash showcase/make_showcase.sh

reproduce:  ## Reproduce the study's numbers and figures offline (datasets -> tables -> figures)
	$(PY) scripts/reproduce_paper.py

figures:  ## Generate figures/*.pdf from the evaluation code paths
	$(PY) scripts/gen_figures.py
