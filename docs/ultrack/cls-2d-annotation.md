# CLS 2D annotation and CTC evaluation runbook

This document is the operational handoff for creating, correcting, and
evaluating the CLS loose-colony reference subset. It records the selected
workflow rather than the earlier crop-selection and Cellpose experiments.

For environment installation, see the
[local macOS setup](ultrack-setup.md#local-macos-setup).

## Current reference status

The reference is **Cellpose/Ultrack-assisted**, not independently drawn ground
truth.

| Item | Current state |
| --- | --- |
| Corrected segmentation | 1,603 frame-level nucleus instances |
| Tracking coverage | 1,603/1,603 instances assigned (100%) |
| Unresolved tracking | None in the final reviewed subset |
| Working track IDs | 196 nonzero IDs before CTC span splitting |
| Tracking seed | Ultrack with `max_distance=50` |
| Comparison run | Fresh Ultrack run with `max_distance=40` |
| Division lineage | Six confirmed events included in the final CTC ground truth |
| Evaluation | Final baseline export passed CTC validation |

Do not evaluate the `max_distance=50` seed as an independent result because it
initialized many reference identities. The `max_distance=40` run is the current
comparison result.

### Annotation data summary

| Measure | Current value |
| --- | ---: |
| Frames | 20 |
| Image size | `1024 × 1024` |
| Segmentation instances | 1,603 |
| Mean segmentation instances per frame | 80.15 |
| Per-frame segmentation range | 73–90 |
| Tracked instances | 1,603 |
| Unassigned instances | 0 |
| Tracking coverage | 100% |
| Working track IDs | 196 |
| CTC-valid exported tracks | 198 |
| Temporally disconnected spans split during export | 2 |
| Manually confirmed divisions | 6 |
| Intentionally excluded objects | 20 |

Confirmed division decisions are stored in
`external/annotations/cls-loose-colony/manual_lineage_review.csv`:

| Mother | Last mother frame | Daughters | First daughter frame |
| ---: | ---: | --- | ---: |
| 47 | 5 | 137, 200 | 6 |
| 61 | 7 | 195, 196 | 8 |
| 58 | 9 | 158, 160 | 10 |
| 197 | 11 | 198, 199 | 12 |
| 100 | 16 | 201, 202 | 17 |
| 78 | 18 | 203, 204 | 19 |

Manual continuation, identity-remapping, and rejected seed-lineage decisions
are stored in
`external/annotations/cls-loose-colony/manual_tracking_corrections.csv`.

The 20 intentionally omitted tiny, ambiguous, or partial-border objects are
recorded in
`external/annotations/cls-loose-colony/manual_segmentation_exclusions.csv`.
They are not present in the final segmentation or tracking masks.

## Dataset and subset

| Item | Value |
| --- | --- |
| Source | `MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif` |
| Signal | H2B nuclear fluorescence |
| Structure | 2D maximum projection over time |
| Frame interval | 20 minutes |
| Selected frames | Data frames 0–19 |
| Excluded frame | Frame 20, because it may follow an unusual time gap |
| Crop | Top-left `(x=2048, y=320)`, width `1024`, height `1024` |
| Array slice | `movie[0:20, 320:1344, 2048:3072]` |
| Downsampling | None |

Expected local input:

```text
external/data/cropped_movies_frame0_19/runner_input/
  t000.tif
  ...
  t019.tif
```

All 20 files must be uint16 images shaped `1024 × 1024`.

## 1. Activate the environment

Run commands from the repository root:

```bash
conda activate ultrack-cell-tracking-local
export NUMBA_CACHE_DIR=/private/tmp/ultrack-numba-cache
```

The cache override avoids write errors from Numba in a read-only environment.
Verify that Cellpose, Napari, Ultrack, and Gurobi work before continuing.

## 2. Create the fixed crop

Use `scripts/annotation/crop_2d_movie.py`; Fiji is not required. Run:

```bash
python scripts/annotation/crop_2d_movie.py \
  --movie external/data/cls_raw/MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif \
  --output-dir external/data/cropped_movies_frame0_19/runner_input \
  --frames 0 20 \
  --crop 2048 320 1024 1024
```

The script refuses to overwrite existing TIFFs. After it finishes, verify that
the directory contains `t000.tif` through `t019.tif` and no additional frames.

## 3. Generate the automated annotation seed

The selected Cellpose configuration is:

| Parameter | Value |
| --- | --- |
| Model | `nuclei` |
| Cell-probability threshold | `-0.5` |
| Flow threshold | `0.4` |
| Diameter | Automatic (`None`) |
| Channels | Grayscale `[0, 0]` |
| GPU | Disabled in the verified local environment |

Generate Cellpose masks and the `max_distance=50` Ultrack tracking seed:

```bash
python scripts/ultrack/run_2d_benchmark.py \
  --input-dir external/data/cropped_movies_frame0_19/runner_input \
  --output-dir external/runs/cls-frames0-19-ultrack-maxdist50 \
  --sequence CLS \
  --method cellpose \
  --frame-start 0 \
  --frame-stop 20 \
  --max-distance 50 \
  --contour-sigma 4 \
  --segmentation-workers 4 \
  --linking-workers 1 \
  --solver-threads 4 \
  --solver GUROBI \
  --cellpose-model nuclei \
  --cellpose-flow-threshold 0.4 \
  --cellpose-cellprob-threshold -0.5
```

Preserve this automated run unchanged. For a new annotation only, initialize
separate working directories from its outputs:

```bash
mkdir -p external/annotations/cls-loose-colony
cp -R \
  external/runs/cls-frames0-19-ultrack-maxdist50/input_labels \
  external/annotations/cls-loose-colony/labels-working
cp -R \
  external/runs/cls-frames0-19-ultrack-maxdist50/CLS_RES \
  external/annotations/cls-loose-colony/tracking-working

python scripts/annotation/initialize_tracking_draft.py
```

Do not repeat these copy commands after manual correction; they would replace
the working annotation. The initializer creates
`tracking-draft-mutual-best/` and refuses to reuse a nonempty output directory.
It transfers a seed ID only when the corrected segment and seed track are
mutual-best overlaps with IoU at least `0.5` and dominance at least `0.8`.

## 4. Correct the annotation in Napari

Open the viewer:

```bash
python scripts/annotation/open_annotation_napari.py
```

### Layer meanings

| Layer | Purpose |
| --- | --- |
| `raw-images` | Image evidence used to make annotation decisions |
| `labels-working` | Corrected nucleus boundary for each frame |
| `track-labels-working` | Track ID assigned to each corrected nucleus |
| `tracking-needs-review` | Magenta outline around a nucleus with no track ID |
| `ultrack-seed-tracks` | Original Ultrack suggestion; it does not update during editing |
| `freehand-annotations` | Temporary freehand shapes before they are committed |

Segmentation label colors do not represent identity across frames. Identity is
stored only in `track-labels-working`.

### Shortcuts

| Key | Action |
| --- | --- |
| `N` | Commit each freehand shape as a new segmentation object |
| `E` | Extend the selected existing segmentation object |
| `A` | Assign the selected existing track ID to the selected segmentation object |
| `R` | Assign the selected segmentation object a new track ID |
| `X` | Clear the selected object's tracking assignment |
| Physical `Control+S` | Save segmentation masks, tracking masks, and checkpoint metadata |

Freehand shapes are temporary. Commit them before saving or closing Napari.

### Segmentation pass

Review every frame before correcting identities.

- Add a missed nucleus only when it is visible and defensible in that frame.
- Use one segmentation label per visible nucleus per frame.
- Correct boundaries using the raw image and adjacent frames as evidence.
- Split touching nuclei only when a visible boundary or temporal evidence
  supports the split.
- Exclude debris that cannot be followed as a nucleus.
- Leave uncertain maximum-projection overlaps unresolved for mentor review.
- Do not infer a boundary for a faint object from a single uncertain frame.

For an already tracked nucleus whose segmentation must change:

1. Pick its ID in `track-labels-working`.
2. Pick the nucleus in `labels-working` and press `X`.
3. Correct the segmentation.
4. Pick the corrected nucleus and press `A` to restore the track ID using the
   corrected boundary.

### Tracking pass

Resolve magenta objects frame by frame.

- At frame 0, pick an unassigned nucleus in `labels-working` and press `R`.
- For a continuation, pick the correct ID in the preceding frame, advance one
  frame, pick the corresponding segmentation object, and press `A`.
- Use `R` only for a genuine new appearance or new daughter identity.
- Use `X` to clear an incorrect assignment before replacing it.
- Treat entry or exit at the crop boundary as an appearance or disappearance.

At a confirmed division, the mother ends before the split and both daughters
receive new IDs. Parent-child lineage must be recorded separately; the current
viewer does not edit `man_track.txt`.

### Decision rubric for difficult cases

- Treat a very dim nucleus as a likely mitotic mother when it disappears and
  is followed by two persistent daughter nuclei in a spatially and temporally
  consistent location.
- Omit a very dim object when it disappears without clear daughter evidence
  and its identity cannot be defended from adjacent frames.
- Do not force a nucleus to keep the same apparent area. A diffuse or
  out-of-focus nucleus may change size; trace the coherent visible signal and
  use position and neighboring nuclei to decide identity.
- Treat `ultrack-seed-tracks` as a suggestion only. Reject proposed divisions
  and identity changes when the raw sequence supports two ordinary
  continuations.
- Leave a case unassigned with track ID `0` when the available frames do not
  support a defensible decision. Record it for mentor review rather than
  forcing an identity.

Representative reviewed decisions:

| Frames | Decision |
| --- | --- |
| 5–7 | Track 47 ends in frame 5 and divides into tracks 137 and 200 in frame 6. |
| 5–9 | A faint continuation of track 61 was restored in frames 6–7; daughters 195 and 196 begin in frame 8. |
| 6–12 | The seed proposal `2 → 3, 4` was rejected; the objects continue as tracks 2 and 7. |
| 9–19 | Track 58 divides after frame 9; daughter tracks 158 and 160 begin in frame 10. |
| 8–13 | A diffuse boundary and one missing segmentation were restored so track 1 remains continuous rather than becoming seed track 157. |

Press `Control+S` regularly. A successful save updates:

```text
external/annotations/cls-loose-colony/labels-working/
external/annotations/cls-loose-colony/tracking-draft-mutual-best/
external/annotations/cls-loose-colony/annotation_checkpoint.json
```

## 5. Run the comparison workflow

The current comparison changes only Ultrack `max_distance` from the annotation
seed value of `50` to `40`:

```bash
python scripts/ultrack/run_2d_benchmark.py \
  --input-dir external/data/cropped_movies_frame0_19/runner_input \
  --output-dir external/runs/cls-frames0-19-ultrack-maxdist40-current \
  --sequence CLS \
  --method cellpose \
  --frame-start 0 \
  --frame-stop 20 \
  --max-distance 40 \
  --contour-sigma 4 \
  --segmentation-workers 4 \
  --linking-workers 1 \
  --solver-threads 4 \
  --solver GUROBI \
  --cellpose-model nuclei \
  --cellpose-flow-threshold 0.4 \
  --cellpose-cellprob-threshold -0.5
```

The recorded run produced 1,490 tracked detections, 207 tracks, and 44 proposed
lineage entries. Its complete configuration and runtimes are in
`external/runs/cls-frames0-19-ultrack-maxdist40-current/run_report.json`.

## 6. Export and evaluate in CTC format

Install the pinned evaluator once:

```bash
python -m pip install py-ctcmetrics==1.3.3
```

Export the working reference and comparison result:

```bash
python scripts/annotation/export_provisional_ctc.py \
  --segmentation-dir external/annotations/cls-loose-colony/labels-working \
  --tracking-dir external/annotations/cls-loose-colony/tracking-draft-mutual-best \
  --result-dir external/runs/cls-frames0-19-ultrack-maxdist40-current/CLS_RES \
  --output-root external/ctc/cls-loose-colony-final-maxdist40 \
  --sequence 01 \
  --frames 20
```

The exporter creates:

```text
external/ctc/cls-loose-colony-final-maxdist40/
  01_GT/
    SEG/man_seg000.tif ... man_seg019.tif
    TRA/man_track000.tif ... man_track019.tif
    TRA/man_track.txt
  01_RES/
    mask000.tif ... mask019.tif
    res_track.txt
  provisional_ctc_export.json
```

It splits temporally disconnected reference IDs into valid CTC spans and
records every change in `provisional_ctc_export.json`. The exporter initially
writes parent IDs as `0`. For the final package, the six relationships in
`manual_lineage_review.csv` were inserted into `01_GT/TRA/man_track.txt`. The
final manifest records this lineage-aware post-processing step.

Run CTC evaluation:

```bash
python scripts/ultrack/evaluate_ctc_result.py \
  --ground-truth-dir external/ctc/cls-loose-colony-final-maxdist40/01_GT \
  --result-dir external/ctc/cls-loose-colony-final-maxdist40/01_RES \
  --output-dir external/ctc/cls-loose-colony-final-maxdist40/evaluation \
  --dataset CLS-loose-colony-frames0-19-final \
  --method cellpose-ultrack-maxdist40 \
  --num-workers 1
```

The final ground truth contains 1,603 fully tracked instances, 198 exported
CTC tracks, and six divisions. The unchanged `max_distance=40` result contains
207 predicted tracks. The result passed CTC format validation against the
updated ground truth.

| CTC metric | Score |
| --- | ---: |
| Valid | 1 |
| DET | 0.924142 |
| SEG | 0.916406 |
| TRA | 0.914957 |
| LNK | 0.845683 |
| IDF1 | 0.831244 |
| CT | 0.395062 |
| OP_CSB | 0.920274 |
| OP_CTB | 0.915682 |
| AOGM | 1544.0 |
| Missed nuclei (`FN`) | 111 |
| Missing links (`EA`) | 182 |

These metrics measure the fixed Cellpose-Ultrack result against the final
reference; they do not measure the quality of the ground truth itself. The
reference remains assisted by Cellpose and the `max_distance=50` seed, so
shared errors with the automated workflow remain a possible limitation.

`scripts/ultrack/evaluate_reviewed_subset.py` provides optional diagnostics
that explicitly ignore unassigned objects. Its precision, recall, IoU, and
identity outputs are **not CTC metrics** and should not replace the table above.

## 7. Parameter sweep

The parameter sweep tested four Ultrack settings against the same final ground
truth. Cellpose was not rerun for each experiment: every run reused the same
20 precomputed instance-label images. This isolates changes in Ultrack rather
than mixing segmentation-model and tracking changes.

### Parameters tested

- **`power`** controls the exponent applied to link scores before optimization.
  A larger value suppresses moderate or weak links more strongly, while a
  smaller value retains more of their original weight.
- **`disappear_weight`** controls the penalty for ending a track. A more
  negative value makes Ultrack more reluctant to let a nucleus disappear,
  which can preserve continuity but can also encourage incorrect links.
- **`max_distance`** is the maximum centroid distance allowed when Ultrack
  creates candidate links between consecutive frames. Larger values can
  accommodate faster motion but introduce more possible incorrect links.
- **`min_area`** is the smallest Ultrack segmentation candidate retained as a
  possible nucleus. Lower values retain more small objects; higher values
  remove more small candidates and may also remove genuine nuclei.

### Experiment design and runs

This was a one-factor-at-a-time sweep. The baseline used `power=4`,
`disappear_weight=-0.001`, `max_distance=40`, and `min_area=100`. Each sweep
run changed only one value while keeping the other three at the baseline.

| Run | `power` | `disappear_weight` | `max_distance` | `min_area` | Cluster result directory |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline | 4 | -0.001 | 40 | 100 | `baseline-max-distance-40/` |
| `power-2` | 2 | -0.001 | 40 | 100 | `power-2/` |
| `power-6` | 6 | -0.001 | 40 | 100 | `power-6/` |
| `disappear-m0p0001` | 4 | -0.0001 | 40 | 100 | `disappear-m0p0001/` |
| `disappear-m0p01` | 4 | -0.01 | 40 | 100 | `disappear-m0p01/` |
| `max-distance-60` | 4 | -0.001 | 60 | 100 | `max-distance-60/` |
| `max-distance-80` | 4 | -0.001 | 80 | 100 | `max-distance-80/` |
| `min-area-50` | 4 | -0.001 | 40 | 50 | `min-area-50/` |
| `min-area-200` | 4 | -0.001 | 40 | 200 | `min-area-200/` |

The Git-tracked sweep provenance, environment, hardware, job IDs, commands,
and score table are recorded in:

- [`run_metadata.yaml`](../../runs/20261207_ultrack_Gardel_CLS_LooseColony_sweep/run_metadata.yaml)
- [`scores.md`](../../runs/20261207_ultrack_Gardel_CLS_LooseColony_sweep/scores.md)

The authoritative cluster outputs are stored in the approved shared location
under this directory name:

```text
Gardel_CLS_LooseColony_H2B_x2048_y0320_1024x1024_t000-019_UltrackSweep_cluster_v1_20261207/
```

Slurm array `2366742` produced all nine complete tracking outputs on repository
commit `1864aba`. Its tasks exited during evaluation because the original
ground-truth archive contained duplicate macOS metadata TIFFs. After those
files were removed, recovery job `2366900` evaluated the retained outputs
successfully. No tracking run was repeated.

### Results

All nine results, including the baseline, passed CTC format validation. Higher
DET, SEG, TRA, and OP_CTB scores are better; lower AOGM and error counts are
better.

| Configuration | Tracks | DET | SEG | TRA | AOGM | FN | EA | OP_CTB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline (`max_distance=40`) | 204 | 0.921273 | 0.913529 | 0.912230 | 1593.5 | 116 | 185 | 0.912880 |
| `power=2` | 247 | 0.935184 | 0.929859 | 0.924238 | 1375.5 | 97 | 167 | 0.927048 |
| `power=6` | 171 | 0.892265 | 0.885579 | 0.884663 | 2094.0 | 163 | 212 | 0.885121 |
| `disappear_weight=-0.0001` | 213 | 0.926762 | 0.918869 | 0.916940 | 1508.0 | 107 | 184 | 0.917904 |
| `disappear_weight=-0.01` | 180 | 0.904117 | 0.896531 | 0.896395 | 1881.0 | 143 | 198 | 0.896463 |
| **`max_distance=60`** | **176** | **0.940112** | **0.932000** | **0.932665** | **1222.5** | **85** | **125** | **0.932332** |
| `max_distance=80` | 171 | 0.939800 | 0.932000 | 0.931894 | 1236.5 | 86 | 125 | 0.931947 |
| `min_area=50` | 207 | 0.923144 | 0.915120 | 0.913993 | 1561.5 | 112 | 185 | 0.914556 |
| `min_area=200` | 204 | 0.921210 | 0.913247 | 0.912230 | 1593.5 | 116 | 185 | 0.912739 |

`max_distance=60` produced the strongest overall result. Relative to the
baseline:

- Increased OP_CTB from 0.912880 to 0.932332.
- Increased TRA from 0.912230 to 0.932665.
- Reduced AOGM from 1593.5 to 1222.5 and missed nuclei from 116 to 85.
- Reduced missing links from 185 to 125.

### Recommendation

For this annotated CLS loose-colony region, use the following configuration as
the current recommendation:

```text
power = 4
disappear_weight = -0.001
max_distance = 60
min_area = 100
```

`max_distance=80` was a close second and produced effectively the same SEG,
but `max_distance=60` had higher DET, TRA, and OP_CTB and lower AOGM. The
recommendation is specific to this 20-frame, 1024-by-1024 region. Because the
sweep varied one parameter at a time, it does not test interactions between
parameters and should be checked on the other team regions before selecting a
dataset-wide configuration.

## 8. Outputs to preserve

### Cluster upload package

Use the following distinctive name for the mentor-facing ground-truth archive:

```text
Gardel_CLS_LooseColony_H2B_x2048_y0320_1024x1024_t000-019_GT_v2_20261207.tar.gz
```

The name records the lab dataset, signal, crop origin, crop size, frame range,
ground-truth status, version, and creation date. The archive contains only the
ground truth and its review records; it does not contain the Ultrack comparison
result. Its top-level directory has the same name without `.tar.gz` and
contains:

```text
01_GT/                       # CTC SEG and TRA ground truth
review_records/              # lineage, correction, and exclusion CSV files
README.md                    # dataset and subset description
ground_truth_manifest.json   # export provenance and counts
```

The clean version 2 archive was created and verified in the approved cluster
storage location:

```text
${APPROVED_SHARED_CLUSTER_ROOT}/annotated/
```

Expected SHA-256:

```text
529e3f593f76081c35d6a39c6a76296d13af32c5a95344f8cf8a84482949c7c2
```

Version 2 differs from version 1 only by removing macOS AppleDouble metadata
files. These files were not annotation data, but their `.tif` suffix caused
the evaluator to double-count the reference masks. The archive was checked to
contain no `._*` or `__MACOSX` entries. The internal value of
`APPROVED_SHARED_CLUSTER_ROOT` remains intentionally omitted from Git.

Keep these ignored local working artifacts. They are not substitutes for the
Git-tracked sweep record linked above:

```text
external/data/cropped_movies_frame0_19/runner_input/        # fixed raw crop
external/runs/cls-frames0-19-ultrack-maxdist50/             # annotation seed
external/annotations/cls-loose-colony/labels-working/       # corrected SEG
external/annotations/cls-loose-colony/tracking-draft-mutual-best/ # corrected TRA
external/annotations/cls-loose-colony/annotation_checkpoint.json
external/annotations/cls-loose-colony/manual_lineage_review.csv
external/annotations/cls-loose-colony/manual_tracking_corrections.csv
external/annotations/cls-loose-colony/manual_segmentation_exclusions.csv
external/runs/cls-frames0-19-ultrack-maxdist40-current/      # comparison run
external/runs/cls-frames0-19-parameter-sweep/                # completed OFAT sweep
external/ctc/cls-loose-colony-final-maxdist40/              # final GT, result, records, and scores
```

Preserve the automated seed separately from all manual corrections. Do not
rerun initialization commands over a working annotation.

## 9. Completion checklist

Completed:

- fixed 20-frame crop;
- Cellpose `-0.5` segmentation initialization;
- manual correction of segmentation and identity errors;
- six confirmed division events included in the CTC lineage;
- 20 out-of-scope objects excluded with an audit record;
- all 1,603 retained instances assigned to tracks;
- fresh `max_distance=40` comparison run;
- final lineage-aware CTC export and evaluation;
- completed authoritative cluster Ultrack parameter sweep;
- Git-tracked parameter-sweep provenance and score record;
- tracking job IDs, scheduler summaries, commands, and hardware recorded;
- clean version 2 ground-truth archive and checksum stored on the cluster; and
- all nine cluster results passed CTC validation.

Remaining project-level follow-up:

- obtain a final second-person spot check if requested; and
- compare the region-level recommendation with the other team regions.
