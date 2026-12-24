PYTHON ?= python3
PIP ?= $(PYTHON) -m pip

.PHONY: help install test bench dashboard report clean

help:
	@echo "jpeg-atlas development targets"
	@echo "  make install     install the package in editable mode with dev extras"
	@echo "  make test        run the full unittest suite"
	@echo "  make bench       regenerate benchmark results under benchmarks/results"
	@echo "  make report      regenerate reports/report.md and reports/dashboard.html"
	@echo "  make clean       remove build artefacts and caches"

install:
	$(PIP) install -e ".[dev]"

test:
	$(PYTHON) -m unittest discover -s tests -t . -v

bench:
	$(PYTHON) benchmarks/run_all.py

report:
	$(PYTHON) -m jpeg_atlas.cli report

clean:
	rm -rf build dist *.egg-info .pytest_cache
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
	find . -name "*.pyc" -delete
