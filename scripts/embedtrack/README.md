# EmbedTrack scripts

Scripts for running and inspecting the pretrained EmbedTrack (KIT-Loe-GE) models.
Inference and visualization scripts are described in [`../README.md`](../README.md).

## Evaluation notebook

[`../../notebooks/embedtrack/embedtrack_pretrained_eval.ipynb`](../../notebooks/embedtrack/embedtrack_pretrained_eval.ipynb)
runs the pretrained KIT-Loe-GE models on CTC training sequences 01 and 02 of
Fluo-N2DH-GOWT1 and Fluo-N2DL-HeLa, scores them, and compares the scores with the
EmbedTrack paper. Its code is in
[`../../src/cell_tracking/embedtrack_eval.py`](../../src/cell_tracking/embedtrack_eval.py).
Run it on a GPU node through
[`../../jobs/embedtrack_pretrained.sh`](../../jobs/embedtrack_pretrained.sh), which
executes the notebook with `jupyter nbconvert` in the `embedtrack` environment
(`environments/embedtrack.yaml`). Submit from the repository root.

## Training smoke test

[`train_gowt1_smoke.sh`](train_gowt1_smoke.sh) is a short Slurm GPU job that checks
EmbedTrack training works on the cluster: it prints the GPU and the EmbedTrack
commit, then runs EmbedTrack's own `embedtrack/scripts/train_gowt1.py` in
`external/EmbedTrack`. Submit from the repository root:

```bash
sbatch scripts/embedtrack/train_gowt1_smoke.sh
```

## Run records

Results are recorded in the `runs/*_embedtrack_*` folders, described in
[`../../runs/README.md`](../../runs/README.md).
