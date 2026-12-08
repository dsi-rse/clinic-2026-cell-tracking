# Common project commands. Run from the repository root.
# Optional local settings can go in an untracked .env file (see .env.example).
-include .env

.PHONY: lint test segmentation-parameters setup check check-segment check-track \
	run-pipeline segment track evaluate

# ---------------------------------------------------------------- checks

# Check style and formatting with the ruff version pinned in .pre-commit-config.yaml.
lint:
	ruff check .
	ruff format --check .

# Run the unit tests (needs the dev dependencies from pyproject.toml).
test:
	PYTHONPATH=src pytest

# ------------------------------------------- tracking pipeline for a new movie
# Runs on the cluster through Slurm; see "Run the tracking pipeline on a new
# movie" in README.md. First run, from a cluster login node:
#   make setup                                        create missing environments
#   make check MOVIE=<movie.tif> OUT=<run folder>     check everything is in place
#   make run-pipeline MOVIE=<movie.tif> OUT=<run folder>
# MOVIE, OUT and the other settings can also go in .env (see .env.example).
#
# Tracking defaults are the best configuration from the CLS loose-colony sweep
# (runs/20261207_ultrack_Gardel_CLS_LooseColony_sweep). Override on the command
# line, e.g. make track OUT=<run folder> MAX_DISTANCE=80.

MOVIE ?=
OUT ?=
FRAMES ?=
CROP ?=
GPU ?=
MAX_DISTANCE ?= 60
POWER ?= 4
DISAPPEAR_WEIGHT ?= -0.001
MIN_AREA ?= 100
TRACK_NAME ?=
SBATCH_ARGS ?=

# sbatch passes these to the job scripts through the environment.
export MOVIE OUT FRAMES CROP MAX_DISTANCE POWER DISAPPEAR_WEIGHT MIN_AREA TRACK_NAME \
	CELLPOSE_ENV ULTRACK_ENV CELLPOSE_LOCAL_MODELS_PATH YES

ifeq ($(GPU),1)
SEGMENT_ARGS := --gres=gpu:1
export CELLPOSE_GPU := 1
endif

LOG_ARGS = --output=$(OUT)/logs/%x_%j.out

# Create any missing environment (asks first; YES=1 answers yes) and download
# the Cellpose model.
setup:
	@bash scripts/pipeline/setup_environments.sh

# Check environments, Cellpose model, Gurobi licence, MOVIE and OUT. Nothing is
# submitted. run-pipeline, segment and track run the matching check first.
check:
	@bash scripts/pipeline/check_setup.sh pipeline

check-segment:
	@bash scripts/pipeline/check_setup.sh segment

check-track:
	@bash scripts/pipeline/check_setup.sh track

# Submit segmentation, then tracking once segmentation has succeeded.
run-pipeline: check
	@set -e; mkdir -p "$(OUT)/logs"; \
	seg=$$(sbatch --parsable $(LOG_ARGS) $(SEGMENT_ARGS) $(SBATCH_ARGS) \
		jobs/pipeline_segment.sbatch); seg=$${seg%%;*}; \
	echo "Submitted segmentation job $$seg"; \
	trk=$$(sbatch --parsable $(LOG_ARGS) $(SBATCH_ARGS) \
		--dependency=afterok:$$seg jobs/pipeline_track.sbatch); \
	echo "Submitted tracking job $${trk%%;*} (starts after $$seg succeeds)"; \
	echo "Result: $(OUT)/tracking/01_RES   Logs: $(OUT)/logs"

# Step 1 only: split the movie into frames and segment them with Cellpose.
segment: check-segment
	mkdir -p "$(OUT)/logs"
	sbatch $(LOG_ARGS) $(SEGMENT_ARGS) $(SBATCH_ARGS) jobs/pipeline_segment.sbatch

# Step 2 only: track the labels in $(OUT)/segmentation with Ultrack.
# Add TRACK_NAME=<name> to write to $(OUT)/tracking-<name> instead.
track: check-track
	mkdir -p "$(OUT)/logs"
	sbatch $(LOG_ARGS) $(SBATCH_ARGS) jobs/pipeline_track.sbatch

# Score a CTC result against ground truth, in the evaluation environment
# (environments/ctc-evaluation.yaml). Example:
#   make evaluate GT=<run folder>/01_GT RES=<run folder>/tracking/01_RES
evaluate:
	@test -n "$(GT)" -a -n "$(RES)" || \
		{ echo "Set GT=<CTC 01_GT folder> and RES=<CTC 01_RES folder>"; exit 1; }
	PYTHONPATH=src python scripts/ultrack/evaluate_ctc_result.py \
		--ground-truth-dir "$(GT)" --result-dir "$(RES)"

# ------------------------------------------------------------- experiments

# Run 2D segmentation parameter experiments. Pass options through ARGS, e.g.
#   make segmentation-parameters ARGS="--help"
segmentation-parameters:
	PYTHONPATH=src python scripts/ultrack/run_segmentation_parameters.py $(ARGS)
