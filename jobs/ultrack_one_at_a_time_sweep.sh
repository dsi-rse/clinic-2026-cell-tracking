#!/bin/bash
#SBATCH --job-name=ultrack-sweep
#SBATCH --partition=general
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --array=0-19%10
#SBATCH --output=%x_%A_%a.out
#
# One-at-a-time Ultrack parameter sweep on an existing Cellpose label movie.
# Each array task changes ONE setting from the baseline, runs
# scripts/cls/ultrack_from_labels.py and, if ground truth is given, scores the
# result with ctc_evaluate. Only Ultrack runs, so no GPU is needed.
#
# Usage (submit from the repository root, in a shell where `micromamba activate` works):
#   sbatch jobs/ultrack_one_at_a_time_sweep.sh <labels.tif> <sweep_dir> <gt_dir|none> [baseline options]
#
#   <labels.tif>  Cellpose labels from the baseline run (cellpose_labels.tif)
#   <sweep_dir>   one subfolder per setting is written here, e.g. <sweep_dir>/power_2
#   <gt_dir>      CTC ground-truth folder (containing TRA/ and SEG/), or "none"
#   [baseline options]  settings every run shares, e.g. "--min_area 50 --max_distance 35"
#                       for the CLS crop. The swept setting comes after them, so it
#                       replaces the baseline value of that one setting.
#
# Optional variables: ULTRACK_ENV, EVAL_ENV, REPO_ROOT (same as ultrack_cellpose.sh).
set -e

USAGE="usage: sbatch jobs/ultrack_one_at_a_time_sweep.sh <labels.tif> <sweep_dir> <gt_dir|none> [baseline options]"
LABELS=${1:?$USAGE}
SWEEP_DIR=${2:?$USAGE}
GT=${3:?$USAGE}
shift 3
BASE_OPTIONS="$@"

# One entry per array task: "<setting> <value>".
# If you change this list, change --array above to 0-(number of entries - 1).
SETTINGS=(
  "max_distance 5" "max_distance 10" "max_distance 15" "max_distance 25" "max_distance 35" "max_distance 50"
  "min_area 10" "min_area 20" "min_area 50" "min_area 100" "min_area 200"
  "power 1" "power 2" "power 4" "power 8"
  "disappear_weight 0" "disappear_weight -0.001" "disappear_weight -0.01" "disappear_weight -0.1" "disappear_weight -1"
)
read -r NAME VALUE <<< "${SETTINGS[$SLURM_ARRAY_TASK_ID]}"
OUT=$SWEEP_DIR/${NAME}_${VALUE}

ULTRACK_ENV=${ULTRACK_ENV:-cell-tracking-ultrack-cellpose}
EVAL_ENV=${EVAL_ENV:-cell-tracking-ctc-evaluation}
REPO_ROOT=${REPO_ROOT:-$SLURM_SUBMIT_DIR}
SCRIPT=$REPO_ROOT/scripts/cls/ultrack_from_labels.py

# Stop early, with a clear message, if something is missing
if [ ! -f "$SCRIPT" ]; then
  echo "Not found: $SCRIPT. Submit from the repository root or set REPO_ROOT." >&2
  exit 1
fi
if [ ! -f "$LABELS" ]; then
  echo "Labels not found: $LABELS" >&2
  exit 1
fi
if [ "$GT" != "none" ] && [ ! -d "$GT" ]; then
  echo "Ground-truth folder not found: $GT (use 'none' to skip scoring)" >&2
  exit 1
fi
if [ -z "$MAMBA_EXE" ]; then
  echo "MAMBA_EXE is not set. Submit from a shell where 'micromamba activate' works." >&2
  exit 1
fi

# Load micromamba (sbatch passes MAMBA_EXE and MAMBA_ROOT_PREFIX on from your shell)
eval "$("$MAMBA_EXE" shell hook -s bash)"
micromamba activate "$ULTRACK_ENV"

# Record what was run
mkdir -p "$OUT"
{
  echo "job:          ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} on $(hostname)"
  echo "date:         $(date)"
  echo "git commit:   $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null)"
  echo "labels:       $LABELS"
  echo "ground truth: $GT"
  echo "swept:        $NAME = $VALUE"
  echo "options:      $BASE_OPTIONS --$NAME $VALUE"
} > "$OUT/job_info.txt"

# 1. Ultrack with one setting changed
python -u "$SCRIPT" "$LABELS" "$OUT" $BASE_OPTIONS --"$NAME" "$VALUE"

# 2. Score against the ground truth, if one was given
if [ "$GT" != "none" ]; then
  micromamba activate "$EVAL_ENV"
  ctc_evaluate --gt "$GT" --res "$OUT/ctc/01_RES" -n 8 --csv-file "$OUT/scores.csv" | tee "$OUT/scores.txt"
fi
echo "Done: $OUT"