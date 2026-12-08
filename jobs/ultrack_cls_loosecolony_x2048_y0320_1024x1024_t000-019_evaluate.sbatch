#!/usr/bin/env bash
#SBATCH --job-name=cls_x2048_eval
#SBATCH --partition=general
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:30:00

set -euo pipefail

: "${REPO_ROOT:?REPO_ROOT is required}"
: "${GT_DIR:?GT_DIR is required}"
: "${WORK_ROOT:?WORK_ROOT is required}"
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

source "$HOME/.bashrc"
eval "$(micromamba shell hook --shell bash)"
micromamba activate cell-tracking-ctc-evaluation

export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

echo "Evaluation job: ${SLURM_JOB_ID}"
echo "Node: $(hostname)"
echo "Repository commit: $(git -C "$REPO_ROOT" rev-parse HEAD)"

for name in "${names[@]}"; do
  result_dir="$WORK_ROOT/$CLUSTER_RUN_NAME/$name/01_RES"
  evaluation_dir="$WORK_ROOT/$CLUSTER_RUN_NAME/$name/evaluation"

  if [[ ! -f "$result_dir/res_track.txt" ]]; then
    echo "Missing completed CTC result: $result_dir" >&2
    exit 1
  fi

  echo "Evaluating: $name"

  python "$REPO_ROOT/scripts/ultrack/evaluate_ctc_result.py" \
    --ground-truth-dir "$GT_DIR" \
    --result-dir "$result_dir" \
    --output-dir "$evaluation_dir" \
    --dataset Gardel_CLS_LooseColony_H2B \
    --method "$name" \
    --num-workers 1
done

echo "All nine evaluations completed."