# Hand-corrected ground truth for a UChicago movie

These scripts build a small segmentation-and-tracking ground truth for a crop of
a Gardel Lab movie, starting from Cellpose and Ultrack predictions and
correcting them by hand in napari. The ground truth is then used to score
Ultrack settings (see the
[max_distance sweep record](../../docs/ultrack/gardel-max-distance-sweep.md)).

The workflow, in order:

1. Crop the movie and segment it with Cellpose: `segment_crop.py`.
2. Track the masks with Ultrack: `../ultrack/sweep_max_distance.py`.
3. Correct masks and track identities by hand: `annotate_ground_truth.py`.
4. Export the corrections as a CTC ground truth: `export_ground_truth.py`.
5. Score Ultrack runs against it: `../../jobs/ultrack_sweep.sh`.

Shared functions live in
[`../../src/cell_tracking/annotation.py`](../../src/cell_tracking/annotation.py).
Run every command from the repository root. `AMANDA_DATA_ROOT` and `RUN_ROOT`
are the cluster locations recorded in `config/data_paths.yaml`.

**Data rules.** Per [`DataPolicy.md`](../../DataPolicy.md), the movie and
everything derived from it (crops, masks, ground truth, Ultrack outputs) stay
in the approved project directory on the cluster. None of it is committed. Only
code and metric summary tables go in Git.

## 1. Crop and segment

Uses the Cellpose 4 environment from
[`../ultrack/README.md`](../ultrack/README.md#separate-cluster-environment)
(Cellpose 4.2.1, default `cpsam` model) on a GPU allocation:

```bash
PYTHONPATH=src python scripts/annotation/segment_crop.py \
    --movie "$AMANDA_DATA_ROOT/MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif" \
    --output-dir "$RUN_ROOT/gardel-loose-colony" \
    --crop 1586 2535 197 1262 --drop-last-frames 1 --diameter 65 --gpu
```

This writes `crop_raw.tif` (20 × 949 × 1065), `pred_seg.tif` and `crop.json`.
The last frame is dropped because of a suspected time gap before it. The
diameter of 65 px is the median nucleus size measured on frame 10.

## 2. Track with Ultrack

Run the sweep with one value to get the starting labels for correction:

```bash
export ULTRACK_PY=<cell-tracking-ultrack environment>/bin/python
export EVAL_PY=<cell-tracking-ctc-evaluation environment>/bin/python
sbatch jobs/ultrack_sweep.sh "$RUN_ROOT/gardel-loose-colony/pred_seg.tif" \
    "$RUN_ROOT/gardel-loose-colony/ctc/01_GT" \
    "$RUN_ROOT/gardel-loose-colony/max-distance-sweep" 40
```

Without a ground truth yet, only the tracking half is needed:
`PYTHONPATH=src $ULTRACK_PY scripts/ultrack/sweep_max_distance.py --labels ... --output-dir ... --max-distance 40`.
Combine its per-frame masks into one stack for napari:

```bash
$ULTRACK_PY -c "import tifffile, numpy as np, glob; d='$RUN_ROOT/gardel-loose-colony'; tifffile.imwrite(d + '/gt_labels.tif', np.stack([tifffile.imread(f) for f in sorted(glob.glob(d + '/max-distance-sweep/max_distance_40/01_RES/mask*.tif'))]))"
```

## 3. Correct by hand in napari

napari needs a display, so this step runs on a laptop with a copy of the crop
and labels, and cannot be automated. Install napari in an environment with this
project's dependencies, then:

```bash
PYTHONPATH=src python scripts/annotation/annotate_ground_truth.py \
    --image crop_raw.tif --labels gt_labels.tif \
    --divisions divisions.csv --error-log error_log.csv
```

Type `helpers()` in napari's console (the `>_` button) for the commands:
`check()` lists gaps, suggested joins and unexplained tracks; `go(id, frame)`
jumps to a nucleus with its label selected; `rename`, `swap`, `divide` and
`split_division` fix identities; `log` records each correction; `save()` writes
the labels and divisions. The rules followed:

- one nucleus keeps one label in every frame;
- at a division the parent's label ends and each daughter gets a new label,
  recorded with `divide(parent, daughter1, daughter2)`;
- a nucleus that leaves the crop and returns gets a new label from its return,
  recorded as a daughter of its earlier label (the CTC way to express a gap).

Copy the corrected files back to the project directory when done.

## 4. Export the ground truth

Runs without a display, in the Ultrack environment:

```bash
PYTHONPATH=src $ULTRACK_PY scripts/annotation/export_ground_truth.py \
    --labels "$RUN_ROOT/gardel-loose-colony/gt_labels.tif" \
    --divisions "$RUN_ROOT/gardel-loose-colony/divisions.csv" \
    --output-dir "$RUN_ROOT/gardel-loose-colony/ctc/01_GT"
```

It writes `TRA/man_trackNNN.tif`, `TRA/man_track.txt` and `SEG/man_segNNN.tif`,
and refuses tracks that are missing in some frames.

## Files in the project directory

| File | What it is | Made by |
| --- | --- | --- |
| `crop_raw.tif` | Cropped raw movie, 20 × 949 × 1065 | `segment_crop.py` |
| `pred_seg.tif` | Cellpose 4 masks for every frame | `segment_crop.py` |
| `crop.json` | Crop, frames, Cellpose settings, nuclei per frame | `segment_crop.py` |
| `gt_labels.tif` | Hand-corrected labels, one ID per track | napari correction |
| `divisions.csv` | Recorded divisions: `daughter_id, parent_id` | napari correction |
| `error_log.csv` | One row per correction: `type, ids, frame, note` | napari correction |
| `ctc/01_GT/` | Ground truth in CTC format | `export_ground_truth.py` |
| `max-distance-sweep/` | One Ultrack run per setting, with scores | `jobs/ultrack_sweep.sh` |

## Code for the max_distance sweep

| File | What it does |
| --- | --- |
| [`../../src/cell_tracking/ultrack_sweep.py`](../../src/cell_tracking/ultrack_sweep.py) | `track_labels_with_ultrack`: runs Ultrack on an instance-label stack with given settings |
| [`../ultrack/sweep_max_distance.py`](../ultrack/sweep_max_distance.py) | Tracks the labels once per `max_distance` value and exports each run in CTC format, plus `sweep_runs.json` |
| [`../ultrack/summarize_sweep.py`](../ultrack/summarize_sweep.py) | Reads each run's `ctc_metrics.csv` and writes one combined table |
| [`../../jobs/ultrack_sweep.sh`](../../jobs/ultrack_sweep.sh) | Slurm job: runs the sweep, scores each run with `../ultrack/evaluate_ctc_result.py`, then summarizes |
