#!/bin/bash
#SBATCH --job-name=pipeline-segment
#SBATCH --partition=general
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.out
set -euo pipefail

# Tracking pipeline, step 1 of 2: split a 2D+time movie into frames and segment
# every frame with Cellpose 3, using the settings tested on the CLS loose-colony
# crop (model "nuclei", cell-probability threshold -0.5, flow threshold 0.4,
# automatic diameter). Step 2 is jobs/pipeline_track.sbatch.
#
# Submit from the repository root with `make segment` or `make run-pipeline`,
# which set these variables:
#   MOVIE         TIFF movie shaped (T, Y, X), for example a maximum projection
#   OUT           output folder; writes OUT/frames and OUT/segmentation
#   FRAMES        optional "START STOP" frame range (STOP exclusive)
#   CROP          optional "X Y WIDTH HEIGHT" region
#   CELLPOSE_GPU  set to 1 to run Cellpose on a GPU (request one with --gres)
# Optional: CELLPOSE_ENV (default cell-tracking-ultrack-cellpose, created from
# environments/ultrack-cellpose.yaml) and CELLPOSE_LOCAL_MODELS_PATH (shared
# Cellpose model cache).

: "${MOVIE:?MOVIE is required}"
: "${OUT:?OUT is required}"

cd "${SLURM_SUBMIT_DIR:-.}"
REPO_ROOT=$PWD

source "$HOME/.bashrc"
eval "$(micromamba shell hook --shell bash)"
micromamba activate "${CELLPOSE_ENV:-cell-tracking-ultrack-cellpose}"
export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

echo "Movie: $MOVIE"
echo "Output: $OUT"
echo "Repository commit: $(git -C "$REPO_ROOT" rev-parse HEAD)"

# FRAMES and CROP hold several numbers, so they are left unquoted on purpose.
# shellcheck disable=SC2086
python scripts/annotation/crop_2d_movie.py \
    --movie "$MOVIE" \
    --output-dir "$OUT/frames" \
    ${FRAMES:+--frames $FRAMES} \
    ${CROP:+--crop $CROP}

python scripts/ultrack/run_2d_benchmark.py \
    --input-dir "$OUT/frames" \
    --output-dir "$OUT/segmentation" \
    --sequence 01 \
    --method cellpose \
    --labels-only \
    --cellpose-model nuclei \
    --cellpose-flow-threshold 0.4 \
    --cellpose-cellprob-threshold -0.5 \
    ${CELLPOSE_LOCAL_MODELS_PATH:+--cellpose-model-cache "$CELLPOSE_LOCAL_MODELS_PATH"} \
    ${CELLPOSE_GPU:+--cellpose-gpu}

echo "Segmentation complete: $OUT/segmentation/input_labels"
