.SILENT:
.ONESHELL:
# -e: stop a recipe at its first failing command. With .ONESHELL alone only the last one counts.
.SHELLFLAGS := -ec
.PHONY: \
	install install_models install_image_ocr install_local_nlp install_v2_nlp \
	setup setup_uv setup_dev setup_claude_code setup_npm_tools setup_lychee \
	test test_contracts test_stream test_adapters test_rerun test_fix_snapshots \
	lint lint_md lint_links validate clean help \
	docs docs_serve docs_index docs_contracts \
	changelog_new changelog_preview changelog_release \
	stream run_local
.DEFAULT_GOAL := help

VERBOSE ?=
ifndef VERBOSE
  RUFF_QUIET := --quiet
  PYTEST_QUIET := -q --tb=short --no-header
endif

# Pinned setup tools (#303). UV_INSTALLER_SHA256 is GitHub's sha256 of the uv-installer.sh asset
# of the immutable uv release UV_VERSION: bump both together. MARKDOWNLINT_CLI2_VERSION matches
# the markdownlint-cli2 that CI's lint workflow runs.
# LYCHEE_SHA256 is GitHub's sha256 of the x86_64 linux-gnu tarball of the lychee release
# LYCHEE_VERSION (#311). That release is not immutable, so the digest is pinned here rather than
# read from the release at install time: bump both together. CLAUDE_CODE_VERSION is an exact npm
# version from the `latest` dist-tag; the package's per-platform binary is an optional dependency
# of the same exact version. This pin is weaker than the uv and lychee pins: no digest is kept
# here, so integrity comes from the npm registry only, and the package's postinstall script runs
# at install. Each pin applies only when the tool is missing.
UV_VERSION := 0.13.7
UV_INSTALLER_SHA256 := d263ee68314cf5bea36b08e6bd9e2c4563240d7adb73756cf33af5c199b92db4
MARKDOWNLINT_CLI2_VERSION := 0.22.0
LYCHEE_VERSION := 0.24.2
LYCHEE_SHA256 := 1f4e0ef7f6554a6ed33dd7ac144fb2e1bbed98598e7af973042fc5cd43951c9a
CLAUDE_CODE_VERSION := 2.1.341
# Printed when a checksum check fails; the check itself fails closed either way.
SHA256_HINT := checksum check failed: the download does not match its pinned digest, or sha256sum is missing or is not GNU sha256sum (coreutils)


# MARK: SETUP


install:  ## Install dev deps (uv sync)
	uv sync

# The no-sudo installers put uv and lychee in ~/.local/bin, which a fresh shell may not have on
# PATH; later recipes and version checks need them.
setup setup_uv setup_dev setup_claude_code setup_npm_tools setup_lychee: export PATH := $(HOME)/.local/bin:$(PATH)

# Entry point for the polyforge host convention (runs on every attach): uv + frozen deps, then dev tools.
setup: setup_uv setup_dev  ## Standard setup: setup_uv, then setup_dev

setup_uv:  ## Install pinned uv if missing (~/.local/bin, no sudo, checksum-verified), then frozen deps
	set -e
	if command -v uv > /dev/null 2>&1; then
		echo "uv already installed: $$(uv --version)"
	else
		installer=$$(mktemp)
		trap 'rm -f "$$installer"' EXIT
		curl --proto '=https' --tlsv1.2 -LsSf \
			"https://github.com/astral-sh/uv/releases/download/$(UV_VERSION)/uv-installer.sh" -o "$$installer"
		echo "$(UV_INSTALLER_SHA256)  $$installer" | sha256sum -c --quiet - \
			|| { echo "setup_uv: $(SHA256_HINT)" >&2; exit 1; }
		sh "$$installer"
	fi
	uv sync --frozen

# Prerequisites only, no recipe: setup_uv's frozen sync is the one sync, and no sub-make means
# `make -n` runs nothing. Run setup serially: under -j, setup_claude_code and setup_npm_tools run
# two global npm installs at once, which is untested.
setup_dev: setup_uv setup_claude_code setup_npm_tools setup_lychee  ## Full dev env: frozen uv deps + claude-code + npm tools + lychee

setup_claude_code:  ## Install pinned Claude Code CLI if missing (npm, exact version)
	set -e
	if command -v claude > /dev/null 2>&1; then
		echo "claude already installed: $$(claude --version)"
	else
		npm install -gs "@anthropic-ai/claude-code@$(CLAUDE_CODE_VERSION)"
		version="$$(claude --version)"
		echo "claude installed: $$version"
	fi

setup_npm_tools:  ## Install npm-based dev tools (markdownlint-cli2) if missing
	set -e
	if command -v markdownlint-cli2 > /dev/null 2>&1; then
		echo "markdownlint-cli2 already installed"
	else
		npm install -gs "markdownlint-cli2@$(MARKDOWNLINT_CLI2_VERSION)"
		version="$$(markdownlint-cli2 --version)"
		echo "markdownlint-cli2 version: $$version"
	fi

setup_lychee:  ## Install pinned lychee link checker if missing (~/.local/bin, no sudo, checksum-verified)
	set -e
	if command -v lychee > /dev/null 2>&1; then
		echo "lychee already installed: $$(lychee --version)"
	else
		mkdir -p ~/.local/bin
		tmp=$$(mktemp -d)
		trap 'rm -rf "$$tmp"' EXIT
		curl --proto '=https' --tlsv1.2 -sSfL \
			"https://github.com/lycheeverse/lychee/releases/download/lychee-v$(LYCHEE_VERSION)/lychee-x86_64-unknown-linux-gnu.tar.gz" \
			-o "$$tmp/lychee.tar.gz"
		echo "$(LYCHEE_SHA256)  $$tmp/lychee.tar.gz" | sha256sum -c --quiet - \
			|| { echo "setup_lychee: $(SHA256_HINT)" >&2; exit 1; }
		tar xzf "$$tmp/lychee.tar.gz" -C "$$tmp"
		install -m 755 "$$tmp"/lychee-*/lychee ~/.local/bin/lychee
		version="$$(lychee --version)"
		echo "lychee installed: $$version"
	fi

install_image_ocr:  ## Use case: extract image samples — installs Tesseract + eng (system pkg)
	if command -v apt-get > /dev/null 2>&1; then
		sudo apt-get update -qq && sudo apt-get install -y tesseract-ocr tesseract-ocr-eng
	elif command -v dnf > /dev/null 2>&1; then
		sudo dnf install -y tesseract tesseract-langpack-eng
	else
		echo "Unsupported package manager. Install tesseract-ocr + eng traineddata manually."
		exit 1
	fi
	tesseract --list-langs

install_local_nlp:  ## Use case: `local` leg with NER entities — installs spaCy extra + en_core_web_sm
	uv sync --extra local
	uv run python -m spacy download en_core_web_sm

install_v2_nlp: install_local_nlp  ## Deprecated alias for install_local_nlp; will be removed in §0.5.0

install_models: install_local_nlp  ## Deprecated alias for install_local_nlp; will be removed in §0.5.0


# MARK: STREAM


stream:  ## Run NDJSON stream pipeline (usage: SEED='{"root":"."}' make stream STAGES=discover)
	echo '$(SEED)' | uv run doc-pipeline $(STAGES)

run_local:  ## Run the offline local leg on one sample, no API key (usage: make run_local SAMPLE=path)
	test -n "$(SAMPLE)" || (echo "SAMPLE required, e.g. make run_local SAMPLE=samples/legal/us/us-open-government-act-2007.pdf"; exit 2)
	uv run python -m doc_pipeline_engine.harness $(SAMPLE) --local-only --output-dir outputs

test_stream:  ## Run stream interface tests only
	uv run pytest tests/test_stream.py -v

test_adapters:  ## Run adapter registry and implementation tests only
	uv run pytest tests/test_adapters.py -v


# MARK: QUALITY


test:  ## Run full test suite
	echo "--- test$(if $(PYTEST_QUIET), [quiet])"
	uv run pytest $(PYTEST_QUIET)

test_contracts:  ## Pydantic model round-trip tests
	uv run pytest tests/test_models_round_trip.py -v

test_rerun:  ## Rerun only failed tests (use during fix iterations)
	uv run pytest --lf -x

test_fix_snapshots:  ## Run tests and auto-fix inline-snapshot expected values
	uv run pytest --inline-snapshot=fix

lint:  ## Lint Python with ruff
	echo "--- lint$(if $(RUFF_QUIET), [quiet])"
	uv run ruff check $(RUFF_QUIET) .

lint_md:  ## Lint Markdown (rules + ignores in .markdownlint-cli2.jsonc)
	echo "--- lint_md"
	if command -v markdownlint-cli2 > /dev/null 2>&1; then
		markdownlint-cli2
	else
		echo "markdownlint-cli2 not installed — run: npm install -g markdownlint-cli2"
	fi

lint_links:  ## Check links in Markdown (lychee, see lychee.toml)
	echo "--- lint_links"
	if command -v lychee > /dev/null 2>&1; then
		lychee .
	else
		echo "lychee not installed — see https://github.com/lycheeverse/lychee"
	fi

validate:  ## Pre-commit gate: lint + test + lint_md + lint_links
	set -e
	$(MAKE) -s lint
	$(MAKE) -s test
	$(MAKE) -s lint_md
	$(MAKE) -s lint_links


# MARK: DOCS


docs_contracts:  ## Regenerate docs/contracts.md from src/doc_pipeline_engine/models/
	uv run python scripts/gen_contracts_md.py
	@if ! git diff --quiet docs/contracts.md; then \
		echo "docs/contracts.md drifted from src/doc_pipeline_engine/models/ — review the diff"; \
		exit 1; \
	fi

docs_index:  ## Regenerate docs/docstrings.md (auto-generated API ref index)
	PREFIX="::: "
	find src -type f -name "*.py" -not -name "__*__*" -printf "%P\n" \
		| sed 's/\//./g' | sed 's/\.py$$//' \
		| sed "s/^/$$PREFIX/" | sort > docs/docstrings.md

docs:  ## Build the mkdocs site under site/ (uses --only-group docs)
	$(MAKE) -s docs_index
	uv run --only-group docs mkdocs build

docs_serve:  ## Live-reload mkdocs dev server (requires `uv sync --only-group docs`)
	$(MAKE) -s docs_index
	uv run --only-group docs mkdocs serve


# MARK: CHANGELOG


changelog_new:  ## Create + stage a new changelog fragment under changelog.d/
	uv run scriv create --add

changelog_preview:  ## Preview the assembled release entry without consuming fragments
	uv run scriv print

changelog_release:  ## Collect fragments into CHANGELOG.md (VERSION=X.Y.Z required)
	test -n "$(VERSION)" || (echo "VERSION required, e.g. make changelog_release VERSION=0.2.0"; exit 2)
	uv run scriv collect --version $(VERSION)


# MARK: CLEAN


clean:  ## Remove caches
	rm -rf .pytest_cache .ruff_cache __pycache__ **/__pycache__
	find . -name "*.pyc" -delete


# MARK: HELP


help:  ## Show available recipes
	echo "Usage: make [recipe] [VERBOSE=1]"
	echo ""
	awk '/^# MARK:/ {
		section = substr($$0, index($$0, ":")+2)
		printf "\n\033[1m%s\033[0m\n", section
	}
	/^[a-zA-Z0-9_-]+:.*?##/ {
		helpMessage = match($$0, /## (.*)/)
		if (helpMessage) {
			recipe = $$1
			sub(/:/, "", recipe)
			printf "  \033[36m%-22s\033[0m %s\n", recipe, substr($$0, RSTART + 3, RLENGTH)
		}
	}' $(MAKEFILE_LIST)
