# Ultrack max_distance sweep on a Gardel loose-colony crop

**Result.** Raising Ultrack's `max_distance` from 40 to 80 px cut total tracking
errors (AOGM) by 82% on a hand-corrected ground truth, mainly by removing broken
tracks. Nuclei in this movie move about 40–60 px between frames (20 minutes), so
the original 40 px limit split many tracks.

This page is the experiment record required by
[`docs/reproducibility.md`](../reproducibility.md). How to rerun every step is in
[`scripts/annotation/README.md`](../../scripts/annotation/README.md).

## Data

| Item | Value |
| --- | --- |
| Movie | `MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif` (Gardel Lab, see [UChicago data](../uchicago-data.md)) |
| Content | H2B nuclear label, maximum projection, 2D+t, 20-minute interval |
| Full movie | 21 frames of 4084 × 4084 px |
| Frames used | 0–19 (last frame dropped for a suspected time gap) |
| Crop (rows, columns) | y 1586–2535, x 197–1262 → 20 × 949 × 1065 px |
| Nuclei | 22 (frame 0) to 50 (frame 19) per frame in the Cellpose masks; about 65 px across |

## Ground truth

Built by correcting Ultrack output by hand in napari
(`scripts/annotation/annotate_ground_truth.py`), then exported in CTC format
(`export_ground_truth.py`, which reproduces the scored `man_track.txt` exactly).

- **Segmentation:** every frame corrected (missed, merged and wrong masks).
- **Tracking:** 152 Ultrack track IDs reduced to 60: about 40 broken tracks
  joined, 7 missing frames drawn in, one division recorded (track 6 → 7 and
  149), one nucleus leaving and re-entering the crop recorded (54 → 148).
- **Error log:** `error_log.csv` in the project directory, one row per correction.
- **Limitation (ground truth v1):** about 16 tracks that start or end inside the
  crop were not individually reviewed, so some divisions may be missing. The
  ground truth also started from Ultrack's own output, which favours that
  output; SEG and DET are therefore likely optimistic. Linking metrics are the
  meaningful comparison.

## Method and environment

| Step | Software | Settings |
| --- | --- | --- |
| Segmentation | Cellpose 4.2.1, default model | diameter 65 px |
| Tracking | Ultrack 0.8.0 (`environments/ultrack.yaml`) | `min_area` 500, `max_area` 8000, `min_frontier` 0.5, `n_workers` 1; `max_distance` varied |
| Scoring | py-ctcmetrics 1.3.3 (`environments/ctc-evaluation.yaml`) | `scripts/ultrack/evaluate_ctc_result.py` |

`max_area` and `min_frontier` were added after a first Ultrack run merged
neighbouring nuclei into single labels. Segmentation was first run
interactively on a laptop GPU; `scripts/annotation/segment_crop.py` repeats the
same steps on the cluster.

Command (Slurm, CPU only), from the repository root:

```bash
sbatch jobs/ultrack_sweep.sh <RUN_ROOT>/gardel-loose-colony/pred_seg.tif \
    <RUN_ROOT>/gardel-loose-colony/ctc/01_GT \
    <RUN_ROOT>/gardel-loose-colony/max-distance-sweep 40 60 80
```

## Results

| max_distance (px) | Tracks | SEG | DET | TRA | LNK | IDF1 | CT | AOGM | Missed nuclei (FN) | False nuclei (FP) | Missing links (EA) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 40 | 152 | 0.883 | 0.886 | 0.863 | 0.696 | 0.514 | 0.123 | 1150.5 | 84 | 0 | 189 |
| 60 | 100 | 0.955 | 0.978 | 0.967 | 0.882 | 0.799 | 0.288 | 280 | 15 | 9 | 50 |
| 80 | 95 | 0.960 | 0.985 | 0.975 | 0.902 | 0.841 | 0.310 | 210 | 10 | 10 | 30 |

The ground truth has 60 tracks. The 40 px row reproduces the first scoring of
the original Ultrack run exactly, through the committed scripts and environment
recipes.

- Missing links fell from 189 to 30 and IDF1 rose from 0.51 to 0.84.
- Missed nuclei fell from 84 to 10: Ultrack drops segments it cannot link, so a
  wider linking distance keeps more real nuclei.
- Trade-offs: 10 false detections appeared, and wrong-type links (AOGM_EC) rose
  from 5 to 25, possibly spurious divisions.
- Tracks remain fragmented (95 predicted against 60 true; CT 0.31).

## Next steps

- Extend the sweep past 80 px (100, 120) to see where the gains level off.
- Test division and appearance penalties at the best `max_distance`.
- Finish reviewing the remaining track starts and ends (ground truth v2).
- Compare with crops chosen by other team members, where ground truth exists.
