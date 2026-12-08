# Common project commands. Run from the repository root.
# Optional local settings can go in an untracked .env file (see .env.example).
-include .env

.PHONY: lint test segmentation-parameters

# Check style and formatting with the ruff version pinned in .pre-commit-config.yaml.
lint:
	ruff check .
	ruff format --check .

# Run the unit tests (needs the dev dependencies from pyproject.toml).
test:
	PYTHONPATH=src pytest

# Run 2D segmentation parameter experiments. Pass options through ARGS, e.g.
#   make segmentation-parameters ARGS="--help"
segmentation-parameters:
	python scripts/ultrack/run_segmentation_parameters.py $(ARGS)
