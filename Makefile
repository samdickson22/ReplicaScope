SHELL := /bin/bash
PY := .venv/bin/python
UVICORN := .venv/bin/uvicorn
PYTEST := .venv/bin/pytest

.PHONY: help install seed-cache freeze-fixture compute-delta demo demo-cold api ui test test-fast lint manifest clean

help:
	@echo "ReplicaScope make targets:"
	@echo "  install        — uv sync"
	@echo "  seed-cache     — pre-cache demo fixtures (GROBID TEI, claims JSON, paper labels)"
	@echo "  freeze-fixture — write data/cache/GSE157827/mathys_demo.h5ad + .sha256"
	@echo "  compute-delta  — run pipeline 3x cold, write tests/golden/mathys_expected_delta.json"
	@echo "  demo           — boot FastAPI :8000 + Dash :8050 (DEMO_MODE=1)"
	@echo "  demo-cold      — single end-to-end pipeline run, prints delta_ratio"
	@echo "  manifest       — regenerate .kiro/manifest.json"
	@echo "  test           — pytest -x"
	@echo "  lint           — ruff + black --check"

install:
	uv sync --extra dev

seed-cache:
	$(PY) scripts/seed_cache.py

freeze-fixture:
	$(PY) scripts/freeze_subsample.py

compute-delta:
	$(PY) scripts/compute_expected_delta.py --runs 3

manifest:
	$(PY) scripts/build_kiro_manifest.py

demo: manifest
	@echo "Booting FastAPI :8000 and Dash :8050..."
	@trap 'kill 0' EXIT INT TERM; \
	  ( DEMO_MODE=1 $(UVICORN) app.api.main:app --host 127.0.0.1 --port 8000 --reload ) & \
	  ( DEMO_MODE=1 $(PY) -m app.ui.app ) & \
	  wait

api:
	DEMO_MODE=1 $(UVICORN) app.api.main:app --host 127.0.0.1 --port 8000 --reload

ui:
	DEMO_MODE=1 $(PY) -m app.ui.app

demo-cold:
	$(PY) scripts/compute_expected_delta.py --runs 1

test:
	$(PYTEST)

test-fast:
	$(PYTEST) -x -m "not slow"

lint:
	.venv/bin/ruff check .
	.venv/bin/black --check .

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache **/__pycache__
