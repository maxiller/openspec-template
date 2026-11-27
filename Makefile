.DEFAULT_GOAL := check

PYTHON ?= python3
OPENSPEC ?= openspec

.PHONY: check test example report openspec hooks verify smoke

# One command to run every repository check.
check: test example report openspec smoke

# Unit tests for the validator and the metrics report.
test:
	$(PYTHON) -m unittest discover -s scripts/tests -v

# Validate the reference feedback cycle in strict (pre-archive) mode.
example:
	$(PYTHON) scripts/verify-feedback.py --path examples/feedback --final

# Print the feedback metric report for the reference cycle (baseline).
report:
	$(PYTHON) scripts/feedback-report.py --path examples/feedback

# Validate every active change (non-final); same check as CI and pre-commit.
verify:
	$(PYTHON) scripts/verify-feedback.py --all

# Live gate smoke test: a fresh change with copied templates must walk the
# gates without the placeholder deadlock (worst case: all templates at once).
smoke:
	sh scripts/smoke-gates.sh

# Install the feedback-loop pre-commit hook in this clone.
hooks:
	git config core.hooksPath .githooks
	@echo "core.hooksPath=.githooks";

# OpenSpec-native checks, skipped gracefully when the CLI is absent.
openspec:
	@if command -v $(OPENSPEC) >/dev/null 2>&1; then \
		$(OPENSPEC) validate --all; \
		$(OPENSPEC) doctor; \
	else \
		echo "openspec CLI not found; skipping OpenSpec checks"; \
	fi
