.PHONY: help install hooks format lint ty lint-imports test docs docs-media docs-media-check docs-serve deploy-docs check clean

screens = ls docs/screens | sed 's/\.svg$$//' | uv run xargs -n 1 -P 8 python -m tests.tui.screens

help:
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: hooks ## Install requirements ready for development
	uv sync

hooks: ## Turn on the pre-push hook that runs make check
	git config core.hooksPath scripts/hooks

format: ## Format the code and fix lint
	uv run ruff format .
	uv run ruff check --fix .

lint: ## Check lint and formatting without changing files
	uv run ruff check .
	uv run ruff format --check .

ty: ## Run the type checker
	uv run ty check src tests

lint-imports: ## Check the import contracts in pyproject.toml
	uv run lint-imports

test: ## Run the tests
	uv run pytest -q tests/test_writer.py # It forks, and a parallel run has threads.
	uv run pytest -q -n auto --dist worksteal --ignore tests/test_writer.py

docs: ## Build the documentation and fail on warnings
	uv run zensical build --clean --strict

docs-media: ## Make the docs screenshots again
	$(screens) docs/screens

docs-media-check: ## Fail if a docs screenshot is out of date
	rm -rf .media-check
	$(screens) .media-check > /dev/null
	diff -rq docs/screens .media-check || (diff -r docs/screens .media-check | cut -c 1-300 | head -40; echo "Screenshots are out of date. Run: make docs-media"; exit 1)
	rm -rf .media-check

docs-serve: ## Run a local documentation server
	uv run zensical serve

deploy-docs: docs ## Build and deploy the documentation
	uv run ghp-import --no-jekyll --push --force --message "Deploy docs" site

check: hooks lint ty lint-imports docs docs-media-check test ## Run every check. CI and the pre-push hook run this.

clean: ## Clear tool caches and builds
	rm -rf .pytest_cache .ruff_cache .import_linter_cache dist site .media-check
