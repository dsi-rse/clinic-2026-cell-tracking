#!/bin/bash
#SBATCH --job-name=ultrack-sweep
#SBATCH --partition=general
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.out
set -e

# Track one label stack with Ultrack at several max_distance values, score each
# run against the ground truth, and combine the scores into one table.
#
# Usage, from the repository root:
#   sbatch jobs/ultrack_sweep.sh <labels.tif> <ground-truth 01_GT dir> <output dir> [max_distance ...]
#
# Set these first, to the python of each environment:
#   export ULTRACK_PY=<path to environment from environments/ultrack.yaml>/bin/python
#   export EVAL_PY=<path to environment from environments/ctc-evaluation.yaml>/bin/python

LABELS=${1:?usage: sbatch jobs/ultrack_sweep.sh <labels.tif> <01_GT dir> <output dir> [max_distance ...]}
GROUND_TRUTH=${2:?missing ground-truth 01_GT directory}
OUTPUT_DIR=${3:?missing output directory}
shift 3
if [ "$#" -eq 0 ]; then
    set -- 40 60 80
fi
: "${ULTRACK_PY:?export ULTRACK_PY to the tracking environment's python}"
: "${EVAL_PY:?export EVAL_PY to the evaluation environment's python}"

cd "${SLURM_SUBMIT_DIR:-.}"
export PYTHONPATH="$PWD/src"

"$ULTRACK_PY" -u scripts/ultrack/sweep_max_distance.py \
    --labels "$LABELS" \
    --output-dir "$OUTPUT_DIR" \
    --max-distance "$@"

for RUN_DIR in "$OUTPUT_DIR"/max_distance_*/; do
    RUN_NAME=$(basename "$RUN_DIR")
    "$EVAL_PY" -u scripts/ultrack/evaluate_ctc_result.py \
        --ground-truth-dir "$GROUND_TRUTH" \
        --result-dir "$RUN_DIR/01_RES" \
        --dataset gardel-loose-colony \
        --method "ultrack-cellpose-$RUN_NAME" \
        --num-workers "${SLURM_CPUS_PER_TASK:-4}"
done

"$ULTRACK_PY" scripts/ultrack/summarize_sweep.py \
    --sweep-dir "$OUTPUT_DIR" \
    --output-csv output/gardel_max_distance_sweep.csv

echo "Done"
