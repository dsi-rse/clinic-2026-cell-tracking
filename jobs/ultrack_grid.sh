#!/bin/bash
#SBATCH --job-name=ultrack-grid
#SBATCH --partition=general
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%A_%a.out
#
# Run Ultrack with every combination of settings in <grid_dir>/configs.txt
# (made by scripts/cls/make_ultrack_grid.py) on every region in <regions.txt>,
# and score each run with ctc_evaluate. Each array task runs ONE configuration
# on ALL regions, so every region gets exactly the same settings.
#
# Usage (submit from the repository root, in a shell where `micromamba activate` works):
#   sbatch --array=0-<N-1>%10 jobs/ultrack_grid.sh <grid_dir> <regions.txt>
#   (make_ultrack_grid.py prints the right --array value)
#
# <regions.txt>: one region per line, three columns separated by spaces:
#   <region name> <cellpose_labels.tif> <gt_dir or none>
#   Lines starting with # are ignored.
#
# Output: <grid_dir>/<config_id>/<region>/ with tracks, ctc/01_RES and scores.csv
#
# Optional variables: ULTRACK_ENV, EVAL_ENV, REPO_ROOT (same as ultrack_cellpose.sh).
set -e
set -o pipefail

USAGE="usage: sbatch --array=0-<N-1>%10 jobs/ultrack_grid.sh <grid_dir> <regions.txt>"
GRID_DIR=${1:?$USAGE}
REGIONS=${2:?$USAGE}

ULTRACK_ENV=${ULTRACK_ENV:-cell-tracking-ultrack-cellpose}
EVAL_ENV=${EVAL_ENV:-cell-tracking-ctc-evaluation}
REPO_ROOT=${REPO_ROOT:-$SLURM_SUBMIT_DIR}
SCRIPT=$REPO_ROOT/scripts/cls/ultrack_from_labels.py

# Stop early, with a clear message, if something is missing
if [ -z "$SLURM_ARRAY_TASK_ID" ]; then
  echo "Submit as a job array. $USAGE" >&2
  exit 1
fi
if [ ! -f "$SCRIPT" ]; then
  echo "Not found: $SCRIPT. Submit from the repository root or set REPO_ROOT." >&2
  exit 1
fi
if [ ! -f "$GRID_DIR/configs.txt" ] || [ ! -f "$REGIONS" ]; then
  echo "Need $GRID_DIR/configs.txt (run make_ultrack_grid.py) and $REGIONS." >&2
  exit 1
fi
if [ -z "$MAMBA_EXE" ]; then
  echo "MAMBA_EXE is not set. Submit from a shell where 'micromamba activate' works." >&2
  exit 1
fi

# The configuration for this array task (task 0 = line 1)
LINE=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "$GRID_DIR/configs.txt")
if [ -z "$LINE" ]; then
  echo "No configuration number $SLURM_ARRAY_TASK_ID in $GRID_DIR/configs.txt" >&2
  exit 1
fi
read -r CONFIG_ID OPTIONS <<< "$LINE"
echo "Configuration $CONFIG_ID: $OPTIONS"

# Load micromamba (sbatch passes MAMBA_EXE and MAMBA_ROOT_PREFIX on from your shell)
eval "$("$MAMBA_EXE" shell hook -s bash)"

# Run the configuration on every region. A failure in one region is reported
# and the loop moves on to the next region.
while read -r REGION LABELS GT; do
  case "$REGION" in ""|\#*) continue ;; esac
  OUT=$GRID_DIR/$CONFIG_ID/$REGION
  mkdir -p "$OUT"
  {
    echo "job:          ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} on $(hostname)"
    echo "date:         $(date)"
    echo "git commit:   $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null)"
    echo "config:       $CONFIG_ID"
    echo "options:      $OPTIONS"
    echo "labels:       $LABELS"
    echo "ground truth: $GT"
  } > "$OUT/job_info.txt"

  echo "== $CONFIG_ID on $REGION"
  micromamba activate "$ULTRACK_ENV"
  if ! python -u "$SCRIPT" "$LABELS" "$OUT" $OPTIONS < /dev/null; then
    echo "FAILED: Ultrack, $CONFIG_ID on $REGION" >&2
    continue
  fi

  if [ "$GT" != "none" ]; then
    micromamba activate "$EVAL_ENV"
    if ! ctc_evaluate --gt "$GT" --res "$OUT/ctc/01_RES" -n 8 \
        --csv-file "$OUT/scores.csv" < /dev/null | tee "$OUT/scores.txt"; then
      echo "FAILED: ctc_evaluate, $CONFIG_ID on $REGION" >&2
    fi
  fi
done < "$REGIONS"

echo "Done: $CONFIG_ID"