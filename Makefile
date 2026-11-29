.DEFAULT_GOAL := check

PYTHON ?= python3
OPENSPEC ?= openspec

.PHONY: check test example report openspec hooks verify smoke config-check archive-check

# One command to run every repository check.
check: test example report openspec config-check smoke archive-check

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

# The project config must actually reach the CLI: a guidance entry dropped by
# the config parser is silent otherwise. Skips when the CLI is absent.
config-check:
	sh scripts/check-config-injection.sh

# Archived cycles are historical data, but a half-finished archive is still a
# broken cycle, so validate them in strict mode. Active changes are covered by
# `verify` above; `--final` would fail on them while a cycle is still running.
archive-check:
	$(PYTHON) scripts/verify-feedback.py --archived-only

# Install the feedback-loop pre-commit hook in this clone.
hooks:
	git config core.hooksPath .githooks
	@echo "core.hooksPath=.githooks";

# OpenSpec-native checks. A failure must fail the run: the previous version
# chained commands with ';', so only the status of the last one (doctor) was
# reported and a red validate looked green.
openspec:
	@if ! command -v $(OPENSPEC) >/dev/null 2>&1; then \
		echo "openspec CLI not found; skipping OpenSpec checks"; \
		exit 0; \
	fi; \
	set -e; \
	$(OPENSPEC) validate --all --strict; \
	$(OPENSPEC) doctor
