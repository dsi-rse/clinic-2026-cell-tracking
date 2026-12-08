#!/bin/bash
# Create the micromamba environments the tracking pipeline needs and download
# the Cellpose "nuclei" model.
#
# Run through `make setup` from the repository root. Environments that already
# exist are left unchanged. Each missing environment is created only after you
# answer "y", because creating one takes 10-20 minutes. `make setup YES=1`
# answers yes to every question. Without a terminal to ask in (for example in
# a batch job) and without YES=1, nothing is created.
set -e

if ! command -v micromamba >/dev/null; then
    echo "micromamba not found. Install it or load the cluster's micromamba first."
    exit 1
fi

CELLPOSE_ENV=${CELLPOSE_ENV:-cell-tracking-ultrack-cellpose}
ULTRACK_ENV=${ULTRACK_ENV:-cell-tracking-ultrack}
EVALUATION_ENV=${EVALUATION_ENV:-cell-tracking-ctc-evaluation}
MODEL_DIR=${CELLPOSE_LOCAL_MODELS_PATH:-$HOME/.cellpose/models}

# name, recipe, what the pipeline uses it for
ENVIRONMENTS=(
    "$CELLPOSE_ENV environments/ultrack-cellpose.yaml for segmentation with Cellpose 3"
    "$ULTRACK_ENV environments/ultrack.yaml for tracking with Ultrack"
    "$EVALUATION_ENV environments/ctc-evaluation.yaml for scoring with py-ctcmetrics"
)

env_exists() {
    micromamba env list | awk '{print $1}' | grep -qx "$1"
}

ask() {
    if [[ "${YES:-}" == 1 ]]; then
        return 0
    fi
    if [[ ! -t 0 ]]; then
        echo "  Not created: no terminal to ask in. Run 'make setup YES=1' to create it."
        return 1
    fi
    read -r -p "  $1 [y/N] " reply
    [[ "$reply" =~ ^[Yy] ]]
}

echo "Environments"
for entry in "${ENVIRONMENTS[@]}"; do
    read -r name recipe purpose <<<"$entry"
    if env_exists "$name"; then
        echo "  ✓ $name exists ($purpose)"
        continue
    fi
    echo "  ✗ $name is missing ($purpose)"
    if ask "Create it from $recipe? This takes 10-20 minutes."; then
        micromamba create -y -f "$recipe" -n "$name"
        echo "  ✓ $name created"
    fi
done

echo "Cellpose model"
if [[ -f "$MODEL_DIR/nucleitorch_0" && -f "$MODEL_DIR/size_nucleitorch_0.npy" ]]; then
    echo "  ✓ nuclei model already in $MODEL_DIR"
elif env_exists "$CELLPOSE_ENV"; then
    echo "  Downloading the nuclei model into $MODEL_DIR"
    micromamba run -n "$CELLPOSE_ENV" python -c \
        "from cellpose import models; models.Cellpose(gpu=False, model_type='nuclei')"
    echo "  ✓ nuclei model downloaded"
else
    echo "  Skipped: needs the $CELLPOSE_ENV environment first"
fi

echo "Next: make check MOVIE=<movie.tif> OUT=<new run folder>"
