# Run records

Each folder is a lightweight record of one experiment, named
`<date>_<method>_<dataset>_<short-description>` as set out in
[`docs/reproducibility.md`](../docs/reproducibility.md); the date is when the run
was made. The full outputs (masks, models, Ultrack databases) stay on the
cluster. Only these small files are committed.

## Files in a run folder

| File | What it is | Where it came from | How it is used |
| --- | --- | --- | --- |
| `run_metadata.yaml` | Method, model, dataset, sequences, environment, Slurm job ID, output location | Written when the run was made | States how to reproduce the run |
| `scores.md` | CTC scores (SEG, TRA, DET and so on), compared with the published values where they exist | Copied from the evaluation output | Source of the numbers reported in docs and slides |
| `job_logs/*.out`, `job_logs/*.err` | Slurm standard output and error | Written by Slurm (`#SBATCH --output/--error`) | Evidence that the run finished, and its warnings |
| `*.diff` | Changes made to the third-party method's code to make it run | `git diff` in the method's clone under `external/` | Lets the same changes be applied again to a fresh clone |

## EmbedTrack runs

| Folder | Experiment |
| --- | --- |
| `20261020_embedtrack_Fluo-N2DH-GOWT1_pretrained-kit-loe-ge` | Pretrained KIT-Loe-GE model on GOWT1 training sequences 01 and 02 |
| `20261020_embedtrack_Fluo-N2DL-HeLa_pretrained-kit-loe-ge` | Pretrained KIT-Loe-GE model on HeLa training sequences 01 and 02 |
| `20261027_embedtrack_Fluo-N2DL-HeLa_cross-model-gowt1` | GOWT1-trained model applied to HeLa (cross-dataset test) |
| `20261104_embedtrack_Fluo-N2DL-HeLa_min-size-0.25x` | HeLa with the minimum object size at 0.25× the default (not reproducible, see below) |
| `20261104_embedtrack_Fluo-N2DL-HeLa_min-size-4x` | HeLa with the minimum object size at 4× the default (not reproducible, see below) |
| `20261104_embedtrack_Fluo-N2DL-HeLa_seed-votes-1` | HeLa with the seed-vote threshold at 1 (not reproducible, see below) |
| `20261104_embedtrack_Fluo-N2DL-HeLa_seed-votes-9` | HeLa with the seed-vote threshold at 9 (not reproducible, see below) |

The `20261020` and `20261027` runs were made with the committed
`jobs/embedtrack_run_pretrained.sh`, `jobs/embedtrack_pretrained.sh` and
`scripts/embedtrack/run_pretrained.py`, in the `environments/embedtrack.yaml`
environment with the patches stored in the `20261020` GOWT1 folder.

The four `20261104` runs **cannot be reproduced from this repository**. They were
launched from a clone in a home directory with uncommitted changes that added
`RUN_ARGS` to the job script and `--min-mask-scale` / `--min-cluster-points` to
`run_pretrained.py`; that clone, its code and the raw outputs were lost after the
cluster outage. The scores are kept as recorded at the time. See the
"Reproducibility note" in each folder's `scores.md` and the `reproducibility`
field in its `run_metadata.yaml`.

## Ultrack runs

| Folder | Experiment |
| --- | --- |
| `20261206_ultrack_gardel-loose-colony_max-distance-sweep` | Ultrack `max_distance` 40, 60 and 80 px on Cellpose masks of a Gardel Lab loose-colony crop, scored against a hand-corrected ground truth |

Made with `jobs/ultrack_sweep.sh` in the `environments/ultrack.yaml` and
`environments/ctc-evaluation.yaml` environments; see
[`docs/ultrack/gardel-max-distance-sweep.md`](../docs/ultrack/gardel-max-distance-sweep.md).

## KIT-GE (3) runs

`*_kitge3_*` folders: see the KIT-GE (3) [setup](../docs/kit-ge-3/setup.md) and [evaluation](../docs/kit-ge-3/evaluation.md) notes.
