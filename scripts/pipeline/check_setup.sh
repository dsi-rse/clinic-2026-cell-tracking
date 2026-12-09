#!/bin/bash
# Check that everything the tracking pipeline needs is in place, before any
# Slurm job is submitted. Prints one line per check, with a fix for each
# failure, and exits with an error if anything is missing.
#
# Run through make, which passes MOVIE, OUT and the other settings:
#   make check                 before `make run-pipeline` (segment and track)
#   make check-segment         before `make segment`
#   make check-track           before `make track`
# The argument is the step being checked: pipeline, segment or track.
set -e

MODE=${1:-pipeline}
CELLPOSE_ENV=${CELLPOSE_ENV:-cell-tracking-ultrack-cellpose}
ULTRACK_ENV=${ULTRACK_ENV:-cell-tracking-ultrack}
MODEL_DIR=${CELLPOSE_LOCAL_MODELS_PATH:-$HOME/.cellpose/models}
LICENSE_FILE=${GRB_LICENSE_FILE:-$HOME/gurobi.lic}
FAILURES=0

pass() { echo "  ✓ $1"; }
fail() {
    echo "  ✗ $1"
    echo "      fix: $2"
    FAILURES=$((FAILURES + 1))
}
env_exists() { micromamba env list 2>/dev/null | awk '{print $1}' | grep -qx "$1"; }
has_files() { compgen -G "$1" >/dev/null; }
segments() { [[ "$MODE" == pipeline || "$MODE" == segment ]]; }
tracks() { [[ "$MODE" == pipeline || "$MODE" == track ]]; }

echo "Tools"
if command -v micromamba >/dev/null; then pass "micromamba"; else
    fail "micromamba not found" "load or install micromamba, then rerun"
fi
if command -v sbatch >/dev/null; then pass "sbatch (Slurm)"; else
    fail "sbatch not found" "run make on a cluster login node"
fi

echo "Environments"
for name in $(segments && echo "$CELLPOSE_ENV") $(tracks && echo "$ULTRACK_ENV"); do
    if env_exists "$name"; then pass "$name"; else
        fail "$name is missing" "run 'make setup'"
    fi
done

if segments; then
    echo "Cellpose model"
    if [[ -f "$MODEL_DIR/nucleitorch_0" && -f "$MODEL_DIR/size_nucleitorch_0.npy" ]]; then
        pass "nuclei model in $MODEL_DIR"
    else
        fail "nuclei model not downloaded to $MODEL_DIR" \
            "run 'make setup' (compute nodes may not be able to download it)"
    fi
fi

if tracks; then
    echo "Gurobi"
    if [[ -f "$LICENSE_FILE" ]]; then
        pass "licence file $LICENSE_FILE"
        echo "  ... starting Gurobi with this licence (can take a minute)"
        status=0
        # Starts a Gurobi environment directly with gurobipy, which checks the
        # licence. (Ultrack's own `ultrack check_gurobi` command also loads
        # napari, which fails on a login node without a display.)
        gurobi_test="import gurobipy; gurobipy.Env().dispose(); print('Gurobi environment created successfully.')"
        gurobi_log=$(timeout 180 micromamba run -n "$ULTRACK_ENV" python -c "$gurobi_test" 2>&1) ||
            status=$?
        if grep -q "environment created successfully" <<<"$gurobi_log"; then
            pass "Gurobi licence accepted"
        elif [[ "$status" -eq 124 ]]; then
            fail "Gurobi check gave no answer within 3 minutes" \
                "check this node can reach Gurobi's licence server: micromamba run -n $ULTRACK_ENV python -c \"$gurobi_test\""
        else
            fail "Gurobi did not start with this licence: $(tail -n 1 <<<"$gurobi_log")" \
                "see 'Configure Gurobi' in docs/ultrack/ultrack-setup.md"
        fi
    else
        fail "no Gurobi licence at $LICENSE_FILE" \
            "set up a WLS licence: 'Configure Gurobi' in docs/ultrack/ultrack-setup.md"
    fi
fi

echo "Input and output"
if [[ -z "$OUT" ]]; then
    fail "OUT is not set" "add OUT=<new run folder> to the command or to .env"
else
    # The nearest folder that already exists must be writable, so OUT can be created.
    parent="$OUT"
    while [[ ! -e "$parent" && "$parent" != "/" && "$parent" != "." ]]; do
        parent=$(dirname "$parent")
    done
    if [[ -d "$parent" && -w "$parent" ]]; then
        pass "can write to OUT=$OUT"
    else
        fail "cannot create OUT=$OUT: no write permission in $parent" \
            "check OUT; if it starts with a variable such as \$RUN_ROOT, make sure that variable is set"
    fi
    track_dir="$OUT/tracking${TRACK_NAME:+-$TRACK_NAME}"
    if segments; then
        if has_files "$OUT/frames/t*.tif" || has_files "$OUT/segmentation/*"; then
            fail "$OUT already holds frames or segmentation" \
                "choose a new OUT, or delete the old one"
        else
            pass "OUT=$OUT is new"
        fi
    fi
    if [[ "$MODE" == track ]]; then
        if has_files "$OUT/frames/t*.tif" && has_files "$OUT/segmentation/input_labels/mask*.tif"; then
            pass "frames and labels found in $OUT"
        else
            fail "$OUT has no frames/t*.tif or segmentation/input_labels/mask*.tif" \
                "run 'make segment' with this OUT first, and wait for it to finish"
        fi
    fi
    if tracks && has_files "$track_dir/*"; then
        fail "$track_dir already has results" "add TRACK_NAME=<new name>, or use a new OUT"
    fi
fi

if segments; then
    if [[ -z "$MOVIE" ]]; then
        fail "MOVIE is not set" "add MOVIE=<movie.tif> to the command or to .env"
    elif [[ ! -r "$MOVIE" ]]; then
        fail "cannot read MOVIE=$MOVIE" "check the path and that you have access to the data folder"
    elif env_exists "$ULTRACK_ENV"; then
        # Reads only the TIFF header; checks the shape and the FRAMES and CROP ranges.
        if report=$(micromamba run -n "$ULTRACK_ENV" python -c '
import sys, tifffile
shape = tifffile.TiffFile(sys.argv[1]).series[0].shape
frames = [int(v) for v in sys.argv[2].split()] or [0, shape[0]]
crop = [int(v) for v in sys.argv[3].split()] or [0, 0, shape[-1], shape[-2]]
problems = []
if len(shape) != 3:
    problems.append(f"shape {shape} is not (T, Y, X)")
elif not 0 <= frames[0] < frames[1] <= shape[0]:
    problems.append(f"FRAMES {frames} is outside {shape[0]} frames")
elif crop[0] + crop[2] > shape[2] or crop[1] + crop[3] > shape[1]:
    problems.append(f"CROP {crop} is outside the {shape[2]} x {shape[1]} frame")
print("; ".join(problems) or f"shape {shape}")
sys.exit(1 if problems else 0)
' "$MOVIE" "${FRAMES:-}" "${CROP:-}" 2>&1); then
            pass "MOVIE readable, $report"
        else
            fail "MOVIE: $report" "save the movie as one (T, Y, X) TIFF, or fix FRAMES/CROP"
        fi
    else
        pass "MOVIE readable (shape not checked without $ULTRACK_ENV)"
    fi
fi

echo
if [[ "$FAILURES" -gt 0 ]]; then
    echo "$FAILURES problem(s) found. Nothing was submitted."
    exit 1
fi
echo "All checks passed."
