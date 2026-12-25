# The repo's own tests. There is no CI; this is the whole suite.
#
# It exists because of one trap. Every test under tools/ takes a plain
# interpreter except tools/test_batch_ocr.py, which carries a PEP 723 header
# naming mlx-vlm: run it with python3 and it raises
#
#     ModuleNotFoundError: No module named 'mlx'
#
# which looks exactly like a real failure and has twice been written into a
# merged pull request description as one. Under `uv run`, which reads that
# header and builds the environment, it passes. So the split below is not a
# convenience -- it is the difference between a green suite and a phantom
# failure. See docs/running-a-pass.md, "Running the repo's own tests".
#
#     make test          # everything, the exception included
#     make test-plain    # just the ones a plain interpreter can run
#     make test-uv       # just the PEP 723 ones
#
# The suite is hermetic: no test needs ONS_ARCHIVE_DIR or reaches the PDF
# archive. The two that name it set it themselves, at a fixture.

PYTHON ?= python3
UV ?= uv

# Which tests need `uv` is read off the files rather than listed here, so a
# new PEP 723 test cannot quietly join the plain group and fail there.
# `grep -a` for the house rule on NUL bytes (docs/running-a-pass.md).
TESTS := $(wildcard tools/test_*.py)
# (the \# is for make, which would otherwise read the rest as a comment.)
UV_TESTS := $(shell grep -la '^\# /// script' $(TESTS) 2>/dev/null)
PLAIN_TESTS := $(filter-out $(UV_TESTS),$(TESTS))

.DEFAULT_GOAL := test
.PHONY: test test-plain test-uv lint

# The gate a pass clears before it calls a file done.
#
#     make lint FILE=ONS_167
#
# It is seconds, not minutes: `survey.py` owns the screen counts and
# docs/screens.tsv keeps them, so this reads the table rather than
# re-measuring. Run it after each commit of a pass, not once at the end --
# every class it names was visible when it was skipped, and skipping was
# always a matter of not having one command to ask with.
lint:
	@if [ -z "$(FILE)" ]; then echo "usage: make lint FILE=ONS_167" >&2; exit 2; fi
	@$(PYTHON) -B tools/lint_file.py $(FILE)

# Each test prints its own verdict on its last line, so that is what a pass
# shows. A failure prints everything the test said and stops the suite.
test: test-plain test-uv
	@echo "-- suite green: $(words $(TESTS)) test file(s)"

test-plain:
	@for t in $(PLAIN_TESTS); do \
		printf '%-42s ' "$$t"; \
		if out=$$($(PYTHON) -B "$$t" 2>&1); then \
			printf '%s\n' "$$out" | tail -1; \
		else \
			echo FAIL; printf '%s\n' "$$out"; exit 1; \
		fi; \
	done

test-uv:
	@if [ -z "$(UV_TESTS)" ]; then exit 0; fi; \
	command -v $(UV) >/dev/null 2>&1 || { \
		echo "need $(UV) to run $(UV_TESTS): it carries a PEP 723 header," >&2; \
		echo "and a plain interpreter fails it for want of mlx, not for a bug." >&2; \
		exit 1; }; \
	for t in $(UV_TESTS); do \
		printf '%-42s ' "$$t"; \
		if out=$$($(UV) run "$$t" 2>&1); then \
			printf '%s\n' "$$out" | tail -1; \
		else \
			echo FAIL; printf '%s\n' "$$out"; exit 1; \
		fi; \
	done
