.PHONY: help install hooks format lint ty lint-imports test check clean

help:
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-14s\033[0m %s\n", $$1, $$2}'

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

check: hooks lint ty lint-imports test ## Run every check. CI and the pre-push hook run this.

clean: ## Clear tool caches
	rm -rf .pytest_cache .ruff_cache .import_linter_cache dist
