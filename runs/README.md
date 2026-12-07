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
| `20261104_embedtrack_Fluo-N2DL-HeLa_min-size-0.25x` | HeLa with the minimum object size at 0.25× the default |
| `20261104_embedtrack_Fluo-N2DL-HeLa_min-size-4x` | HeLa with the minimum object size at 4× the default |
| `20261104_embedtrack_Fluo-N2DL-HeLa_seed-votes-1` | HeLa with the seed-vote threshold at 1 |
| `20261104_embedtrack_Fluo-N2DL-HeLa_seed-votes-9` | HeLa with the seed-vote threshold at 9 |

Made with `jobs/embedtrack_run_pretrained.sh` and `jobs/embedtrack_pretrained.sh`
in the `environments/embedtrack.yaml` environment.

## KIT-GE (3) runs

`*_kitge3_*` folders: see the KIT-GE (3) setup notes in `docs/`.
