.DEFAULT_GOAL := check

PYTHON ?= python3
OPENSPEC ?= openspec

.PHONY: check test example report openspec

# One command to run every repository check.
check: test example report openspec

# Unit tests for the validator and the metrics report.
test:
	$(PYTHON) -m unittest discover -s scripts/tests -v

# Validate the reference feedback cycle in strict (pre-archive) mode.
example:
	$(PYTHON) scripts/verify-feedback.py --path examples/feedback --final

# Print the feedback metric report for the reference cycle (baseline).
report:
	$(PYTHON) scripts/feedback-report.py --path examples/feedback

# OpenSpec-native checks, skipped gracefully when the CLI is absent.
openspec:
	@if command -v $(OPENSPEC) >/dev/null 2>&1; then \
		$(OPENSPEC) validate --all; \
		$(OPENSPEC) doctor; \
	else \
		echo "openspec CLI not found; skipping OpenSpec checks"; \
	fi
