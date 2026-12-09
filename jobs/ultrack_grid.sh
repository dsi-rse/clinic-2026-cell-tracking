#!/bin/bash
#SBATCH --job-name=ultrack-grid
#SBATCH --partition=general
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%A_%a.out
#
# Run every Ultrack configuration of a grid (made by scripts/cls/make_ultrack_grid.py)
# on every region of that grid, with scripts/ultrack/run_2d_benchmark.py, and score
# each run with ctc_evaluate. Each array task runs ONE configuration on ALL regions,
# so every region gets exactly the same settings.
#
# Usage (submit from the repository root, in a shell where `micromamba activate` works):
#   sbatch --array=0-<N-1>%10 jobs/ultrack_grid.sh <grid_dir>
#
# Output: <grid_dir>/<config_id>/<region>/ with 01_RES, run_report.json and scores.csv
#
# Optional variables (set them before sbatch, e.g. SOLVER=GUROBI sbatch ...):
#   SOLVER - Ultrack solver, CBC or GUROBI (default: CBC)
#   ULTRACK_ENV - environment with Ultrack + Cellpose (default: cell-tracking-ultrack-cellpose)
#   EVAL_ENV - environment with ctc_evaluate (default: cell-tracking-ctc-evaluation)
#   REPO_ROOT - repository folder (default: the folder you submitted from)
set -e
set -o pipefail

USAGE="usage: sbatch --array=0-<N-1>%10 jobs/ultrack_grid.sh <grid_dir>"
GRID_DIR=${1:?$USAGE}

SOLVER=${SOLVER:-CBC}
ULTRACK_ENV=${ULTRACK_ENV:-cell-tracking-ultrack-cellpose}
EVAL_ENV=${EVAL_ENV:-cell-tracking-ctc-evaluation}
REPO_ROOT=${REPO_ROOT:-$SLURM_SUBMIT_DIR}
SCRIPT=$REPO_ROOT/scripts/ultrack/run_2d_benchmark.py

# Stop early, with a clear message, if something is missing
if [ -z "$SLURM_ARRAY_TASK_ID" ]; then
  echo "Submit as a job array. $USAGE" >&2
  exit 1
fi
if [ ! -f "$SCRIPT" ]; then
  echo "Not found: $SCRIPT. Submit from the repository root or set REPO_ROOT." >&2
  exit 1
fi
if [ ! -f "$GRID_DIR/configs.txt" ] || [ ! -f "$GRID_DIR/regions.txt" ]; then
  echo "Need $GRID_DIR/configs.txt and regions.txt (run make_ultrack_grid.py)." >&2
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
# run_2d_benchmark.py imports helpers from src/cell_tracking
export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

# Run the configuration on every region. A failure in one region is recorded and
# the loop moves on to the next region; the job then ends with an error (below).
FAILURES=""
while read -r REGION FRAMES LABELS GT; do
  case "$REGION" in ""|\#*) continue ;; esac
  OUT=$GRID_DIR/$CONFIG_ID/$REGION
  echo "== $CONFIG_ID on $REGION"

  micromamba activate "$ULTRACK_ENV"
  if ! python -u "$SCRIPT" --input-dir "$FRAMES" --input-label-dir "$LABELS" \
      --output-dir "$OUT" --sequence 01 --method cellpose --solver "$SOLVER" \
      $OPTIONS < /dev/null; then
    echo "FAILED: Ultrack, $CONFIG_ID on $REGION" >&2
    FAILURES="$FAILURES $REGION(Ultrack)"
    continue
  fi

  # Written after the run, because run_2d_benchmark.py needs an empty output folder
  {
    echo "job:          ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID} on $(hostname)"
    echo "date:         $(date)"
    echo "git commit:   $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null)"
    echo "config:       $CONFIG_ID"
    echo "options:      $OPTIONS --solver $SOLVER"
    echo "frames:       $FRAMES"
    echo "labels:       $LABELS"
    echo "ground truth: $GT"
  } > "$OUT/job_info.txt"

  if [ "$GT" != "none" ]; then
    micromamba activate "$EVAL_ENV"
    if ! ctc_evaluate --gt "$GT" --res "$OUT/01_RES" -n 8 \
        --csv-file "$OUT/scores.csv" < /dev/null | tee "$OUT/scores.txt"; then
      echo "FAILED: ctc_evaluate, $CONFIG_ID on $REGION" >&2
      FAILURES="$FAILURES $REGION(ctc_evaluate)"
    fi
  fi
done < "$GRID_DIR/regions.txt"

# End with an error if any region failed, so Slurm marks the job FAILED
if [ -n "$FAILURES" ]; then
  echo "Configuration $CONFIG_ID failed on:$FAILURES" >&2
  exit 1
fi
echo "Done: $CONFIG_ID"