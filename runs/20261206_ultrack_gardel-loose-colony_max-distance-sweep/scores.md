# Ultrack max_distance sweep on the Gardel loose-colony crop

Cellpose 4 masks tracked by Ultrack 0.8.0 at three `max_distance` values, with
`min_area` 500, `max_area` 8000 and `min_frontier` 0.5 fixed. Scored against a
hand-corrected ground truth of 60 tracks with `scripts/ultrack/evaluate_ctc_result.py`
(py-ctcmetrics 1.3.3), Slurm job 2363622.

| max_distance (px) | Tracks | DET | SEG | TRA | OP_CTB | AOGM | AOGM_FN | AOGM_FP | AOGM_ED | AOGM_EA | AOGM_EC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 40 | 152 | 0.886179 | 0.883481 | 0.863060 | 0.873271 | 1150.5 | 84 | 0 | 22 | 189 | 5 |
| 60 | 100 | 0.978455 | 0.954887 | 0.966673 | 0.960780 | 280.0 | 15 | 9 | 28 | 50 | 18 |
| 80 | 95 | 0.985095 | 0.959860 | 0.975004 | 0.967432 | 210.0 | 10 | 10 | 30 | 30 | 25 |

AOGM_0 (the cost of an empty result) is 8401.5 for every run. AOGM_NS (splits
needed) is 0 for every run.

Raising `max_distance` from 40 to 80 px cuts AOGM by 82% (1150.5 to 210),
mainly by removing missing links (189 to 30). Nuclei move about 40–60 px between
frames, so 40 px split many tracks. Interpretation and limitations are in
[`docs/ultrack/gardel-max-distance-sweep.md`](../../docs/ultrack/gardel-max-distance-sweep.md).

## Reproducing

From the repository root, with `ULTRACK_PY` and `EVAL_PY` set to the Python of the
two environments:

    sbatch jobs/ultrack_sweep.sh <RUN_ROOT>/gardel-loose-colony/pred_seg.tif \
        <RUN_ROOT>/gardel-loose-colony/ctc/01_GT \
        <RUN_ROOT>/gardel-loose-colony/max-distance-sweep 40 60 80

How the input masks and ground truth were made is in
[`scripts/annotation/README.md`](../../scripts/annotation/README.md).
