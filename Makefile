.DEFAULT_GOAL := check

# The product's own test command, run by `make check`. Set it once for your
# project (or pass PRODUCT_TEST=... on the command line); empty means skipped.
PRODUCT_TEST ?=

PYTHON ?= python3
# Resolve the CLI like a developer would: a global install first, then the
# project's own devDependency, so `npm i -D @fission-ai/openspec` works.
OPENSPEC ?= $(shell if command -v openspec >/dev/null 2>&1; then echo openspec; \
	elif [ -x node_modules/.bin/openspec ]; then echo ./node_modules/.bin/openspec; fi)

.PHONY: check product-test report openspec hooks verify smoke config-check archive-check publish bootstrap

# One command to run every project check: the process (feedback gates, archived
# cycles, OpenSpec strict validation, config injection, gate smoke) and the
# product's tests.
check: verify archive-check openspec config-check smoke product-test

# The product's tests: PRODUCT_TEST above, or skipped with a note.
product-test:
ifneq ($(strip $(PRODUCT_TEST)),)
	@echo "product tests: $(PRODUCT_TEST)"
	$(PRODUCT_TEST)
else
	@echo "product tests: skipped (set PRODUCT_TEST in Makefile)"
endif

# Feedback-loop metrics over every cycle, the archive included.
report:
	$(PYTHON) scripts/feedback-report.py --all --include-archive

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

# Publish the product to its own repository: opt-in via publish.yaml, one commit
# plus one tag in one atomic push. `check` never touches it.
# See scripts/publish_product.py and README.md "Publish the product".
publish:
	sh scripts/publish-product.sh $(ARGS)

# Verify the machine state and converge what a clone cannot carry: hooks path,
# OpenSpec workflow set. `check` never touches it. See README.md "Compatibility and
# versions" and scripts/bootstrap.py.
bootstrap:
	sh scripts/bootstrap.sh $(ARGS)

# Install the feedback-loop pre-commit hook in this clone.
hooks:
	git config core.hooksPath .githooks
	@echo "core.hooksPath=.githooks";

# OpenSpec-native checks. A failure must fail the run: the previous version
# chained commands with ';', so only the status of the last one (doctor) was
# reported and a red validate looked green. A missing CLI is an error too:
# silently skipping every OpenSpec check is how a project ends up green while
# nothing was validated (ALLOW_MISSING_OPENSPEC=1 makes the skip explicit).
openspec:
	@set -e; \
	bin="$(OPENSPEC)"; \
	if [ -z "$$bin" ]; then \
		if [ "$${ALLOW_MISSING_OPENSPEC:-0}" = "1" ]; then \
			echo "openspec CLI not found; skipping (ALLOW_MISSING_OPENSPEC=1)"; \
			exit 0; \
		fi; \
		echo "error: openspec CLI not found." >&2; \
		echo "       install it globally (https://openspec.dev/docs/installation)," >&2; \
		echo "       add it as a devDependency (npm i -D @fission-ai/openspec)," >&2; \
		echo "       or set ALLOW_MISSING_OPENSPEC=1 to skip these checks on purpose." >&2; \
		exit 1; \
	fi; \
	$$bin validate --all --strict; \
	$$bin doctor

# The template's own repository adds its development targets (framework unit
# tests, the reference cycle, release) through this optional include; a project
# created from the template has no such file, so it is a no-op there.
-include dev.mk
