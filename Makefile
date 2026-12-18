# Build a local Debian package. No target installs software system-wide.
.DEFAULT_GOAL := help
PYTHON ?= /usr/bin/python3
INSTALLER ?= $(HOME)/Downloads/amd_ryzen_master_3.1.2.5621.exe
export INSTALLER
export PYTHONNOUSERSITE := 1
unexport PYTHONPATH
VENV := .venv
PY := $(VENV)/bin/python
DEPS := $(VENV)/.build-deps
.PHONY: help test deb check-input

help:
	@printf '%s\n' 'make test   Run the offline test suite' 'make deb    Build from $$INSTALLER (defaults to the AMD 5621 installer in ~/Downloads)'

$(DEPS): requirements-build.txt
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --disable-pip-version-check --require-hashes --only-binary=:all: -r $<
	@touch $@

check-input:
	@test -f "$$INSTALLER" || { printf 'Missing installer: %s\n' "$$INSTALLER" >&2; exit 1; }
	@for tool in msiextract dpkg-deb desktop-file-validate gcc python3-config; do \
		command -v "$$tool" >/dev/null || { printf 'Missing build tool: %s\n' "$$tool" >&2; exit 1; }; \
	done

test: $(DEPS)
	$(PY) -B -m unittest discover -s tests -v

deb: check-input test
	$(PY) -B build.py "$$INSTALLER" --out dist --work build
