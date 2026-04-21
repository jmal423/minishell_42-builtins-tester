PYTHON ?= python3
VENV ?= .venv
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest
TARGET_DIR ?=

.PHONY: setup test-builtins test-file test-collect clean

setup: $(PYTEST)

$(PYTEST):
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

test-builtins: setup
	@TARGET_DIR="$(TARGET_DIR)" $(PYTEST) -q tests/test_builtin_sources.py

test-file: setup
	@[ -n "$(FILE)" ] || { echo "Set FILE=src/builtins/<name>.c for a single builtin source test." >&2; exit 1; }
	@TARGET_DIR="$(TARGET_DIR)" TEST_FILE="$(FILE)" $(PYTEST) -q tests/test_builtin_sources.py

test-collect: setup
	@TARGET_DIR="$(TARGET_DIR)" TEST_FILE="$(FILE)" $(PYTEST) --collect-only tests/test_builtin_sources.py

clean:
	@rm -rf .pytest_cache tests/__pycache__ tests/.pytest_cache $(VENV)
