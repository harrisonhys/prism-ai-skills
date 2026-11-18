.PHONY: test check build

PYTHON ?= python3

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) build.py --check

build:
	$(PYTHON) build.py
