#!/bin/bash
#SBATCH --job-name=pipeline-track
#SBATCH --partition=general
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=%x_%j.out
set -euo pipefail

# Tracking pipeline, step 2 of 2: track the Cellpose labels from
# jobs/pipeline_segment.sbatch with Ultrack and export a CTC result to
# OUT/tracking/01_RES. Set TRACK_NAME to write to OUT/tracking-<TRACK_NAME>
# instead, for example to retrack the same labels with another setting.
#
# The defaults are the best configuration from the CLS loose-colony sweep
# (runs/20261207_ultrack_Gardel_CLS_LooseColony_sweep): max_distance 60,
# power 4, disappear_weight -0.001, min_area 100. Override any of them with
# MAX_DISTANCE, POWER, DISAPPEAR_WEIGHT or MIN_AREA. The remaining settings
# match that sweep: contour sigma 4, 4 segmentation workers, 1 linking worker
# (parallel linking locks the database on shared storage), Gurobi with 4 threads.
#
# Submit from the repository root with `make track` or `make run-pipeline`,
# which set OUT. Optional: ULTRACK_ENV (default cell-tracking-ultrack, created
# from environments/ultrack.yaml). Gurobi must be licensed on the cluster.

: "${OUT:?OUT is required}"
TRACK_DIR="$OUT/tracking${TRACK_NAME:+-$TRACK_NAME}"

cd "${SLURM_SUBMIT_DIR:-.}"
REPO_ROOT=$PWD

source "$HOME/.bashrc"
eval "$(micromamba shell hook --shell bash)"
micromamba activate "${ULTRACK_ENV:-cell-tracking-ultrack}"
export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

echo "Output: $TRACK_DIR"
echo "Repository commit: $(git -C "$REPO_ROOT" rev-parse HEAD)"
echo "max_distance=${MAX_DISTANCE:-60} power=${POWER:-4}" \
    "disappear_weight=${DISAPPEAR_WEIGHT:--0.001} min_area=${MIN_AREA:-100}"

python scripts/ultrack/run_2d_benchmark.py \
    --input-dir "$OUT/frames" \
    --output-dir "$TRACK_DIR" \
    --sequence 01 \
    --method cellpose \
    --input-label-dir "$OUT/segmentation/input_labels" \
    --max-distance "${MAX_DISTANCE:-60}" \
    --power "${POWER:-4}" \
    --disappear-weight "${DISAPPEAR_WEIGHT:--0.001}" \
    --min-area "${MIN_AREA:-100}" \
    --contour-sigma 4 \
    --segmentation-workers 4 \
    --linking-workers 1 \
    --solver-threads 4 \
    --solver GUROBI

echo "Tracking complete: $TRACK_DIR/01_RES"
