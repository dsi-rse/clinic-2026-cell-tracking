#!/usr/bin/env bash
#SBATCH --job-name=cls_x2048_y0320_sweep
#SBATCH --partition=general
#SBATCH --array=0-8%1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00

set -euo pipefail

: "${REPO_ROOT:?REPO_ROOT is required}"
: "${RAW_DIR:?RAW_DIR is required}"
: "${GT_DIR:?GT_DIR is required}"
: "${WORK_ROOT:?WORK_ROOT is required}"
: "${SOURCE_SWEEP:?SOURCE_SWEEP is required}"
: "${CLUSTER_RUN_NAME:?CLUSTER_RUN_NAME is required}"

names=(
  baseline-max-distance-40
  power-2
  power-6
  disappear-m0p0001
  disappear-m0p01
  max-distance-60
  max-distance-80
  min-area-50
  min-area-200
)

powers=(4 2 6 4 4 4 4 4 4)
disappear_weights=(-0.001 -0.001 -0.001 -0.0001 -0.01 -0.001 -0.001 -0.001 -0.001)
max_distances=(40 40 40 40 40 60 80 40 40)
min_areas=(100 100 100 100 100 100 100 50 200)

index="${SLURM_ARRAY_TASK_ID}"
name="${names[$index]}"

cd "$WORK_ROOT"

label_dir="$SOURCE_SWEEP/cls-frames0-19-ultrack-maxdist40-current/input_labels"
output_dir="$CLUSTER_RUN_NAME/$name"

if [[ -e "$output_dir" ]]; then
  echo "Refusing to overwrite existing output: $output_dir" >&2
  exit 1
fi

source "$HOME/.bashrc"
eval "$(micromamba shell hook --shell bash)"
micromamba activate cell-tracking-ultrack

export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

echo "Run: $name"
echo "Slurm array job: ${SLURM_ARRAY_JOB_ID}"
echo "Slurm array task: ${SLURM_ARRAY_TASK_ID}"
echo "Node: $(hostname)"
echo "Repository commit: $(git -C "$REPO_ROOT" rev-parse HEAD)"
echo "power=${powers[$index]}"
echo "disappear_weight=${disappear_weights[$index]}"
echo "max_distance=${max_distances[$index]}"
echo "min_area=${min_areas[$index]}"

python "$REPO_ROOT/scripts/ultrack/run_2d_benchmark.py" \
  --input-dir "$RAW_DIR" \
  --output-dir "$output_dir" \
  --sequence 01 \
  --method cellpose \
  --frame-start 0 \
  --frame-stop 20 \
  --input-label-dir "$label_dir" \
  --power "${powers[$index]}" \
  --disappear-weight "${disappear_weights[$index]}" \
  --max-distance "${max_distances[$index]}" \
  --min-area "${min_areas[$index]}" \
  --contour-sigma 4 \
  --segmentation-workers 4 \
  --linking-workers 1 \
  --solver-threads 4 \
  --solver GUROBI

micromamba activate cell-tracking-ctc-evaluation
export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

python "$REPO_ROOT/scripts/ultrack/evaluate_ctc_result.py" \
  --ground-truth-dir "$GT_DIR" \
  --result-dir "$output_dir/01_RES" \
  --output-dir "$output_dir/evaluation" \
  --dataset Gardel_CLS_LooseColony_H2B \
  --method "$name" \
  --num-workers 1

echo "Completed tracking and evaluation: $name"
