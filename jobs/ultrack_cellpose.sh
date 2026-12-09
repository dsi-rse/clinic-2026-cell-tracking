#!/bin/bash
#SBATCH --job-name=ultrack-cellpose
#SBATCH --partition=general
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.out
#
# Segment a movie with Cellpose, track it with Ultrack (scripts/cls/cls_2d_pipeline.py)
# and, if a ground-truth folder is given, score the result with ctc_evaluate.
#
# Usage (submit from the repository root, in a shell where `micromamba activate` works):
#   sbatch jobs/ultrack_cellpose.sh <input> <out_dir> <gt_dir|none>
#
#   input: folder of tTTT.tif frames (a CTC sequence) or a T x Y x X .tif movie
#   out_dir: folder for the results; the CTC result is written to out_dir/ctc/01_RES
#   gt_dir: CTC ground-truth folder (containing TRA/ and SEG/), or "none" to skip scoring
#
# Optional variables (set them before sbatch, e.g. ULTRACK_ENV=my-env sbatch ...):
#   ULTRACK_ENV: environment with Ultrack + Cellpose (default: cell-tracking-ultrack-cellpose)
#   EVAL_ENV: environment with ctc_evaluate (default: cell-tracking-ctc-evaluation)
#   REPO_ROOT: repository folder (default: the folder you submitted from)
set -e

USAGE="usage: sbatch jobs/ultrack_cellpose.sh <input> <out_dir> <gt_dir|none> [options]"
INPUT=${1:?$USAGE}
OUT=${2:?$USAGE}
GT=${3:?$USAGE}
shift 3
PIPELINE_OPTIONS="$@"

ULTRACK_ENV=${ULTRACK_ENV:-cell-tracking-ultrack-cellpose}
EVAL_ENV=${EVAL_ENV:-cell-tracking-ctc-evaluation}
REPO_ROOT=${REPO_ROOT:-$SLURM_SUBMIT_DIR}
PIPELINE=$REPO_ROOT/scripts/cls/cls_2d_pipeline.py

# Stop early, with a clear message, if something is missing
if [ ! -f "$PIPELINE" ]; then
  echo "Not found: $PIPELINE. Submit from the repository root or set REPO_ROOT." >&2
  exit 1
fi
if [ ! -e "$INPUT" ]; then
  echo "Input not found: $INPUT" >&2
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
  echo "job:          $SLURM_JOB_ID on $(hostname)"
  echo "date:         $(date)"
  echo "git commit:   $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null)"
  echo "input:        $INPUT"
  echo "ground truth: $GT"
  echo "options:      --gpu $PIPELINE_OPTIONS"
} > "$OUT/job_info.txt"

# 1. Cellpose + Ultrack
python -u "$PIPELINE" "$INPUT" "$OUT" --gpu $PIPELINE_OPTIONS

# 2. Score against the ground truth, if one was given
if [ "$GT" != "none" ]; then
  micromamba activate "$EVAL_ENV"
  ctc_evaluate --gt "$GT" --res "$OUT/ctc/01_RES" -n 8 --csv-file "$OUT/scores.csv" | tee "$OUT/scores.txt"
fi
echo "Done: $OUT"