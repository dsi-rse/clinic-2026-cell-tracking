# Environments

Conda/micromamba recipes for the GPU and cluster workflows. The tracking
methods need different, partly incompatible package versions (for example,
Cellpose 3 needs NumPy below 2.1), so each workflow has its own environment.
Create one with `micromamba create --file environments/<name>.yaml`.

| File | Environment name | Used for | Key pinned packages |
| --- | --- | --- | --- |
| `ultrack.yaml` | `cell-tracking-ultrack` | Base Ultrack tracking, 3D tracking of saved masks, ensembles, sweeps | Python 3.12, Ultrack 0.8.0 |
| `ultrack-stardist.yaml` | `cell-tracking-ultrack-stardist` | StarDist-to-Ultrack 2D benchmarks | Ultrack 0.8.0, StarDist 0.9.2, TensorFlow 2.21.0 |
| `ultrack-cellpose.yaml` | `cell-tracking-ultrack-cellpose` | Cellpose-to-Ultrack 2D benchmarks on the cluster | Ultrack 0.8.0, Cellpose 3.1.1.3 (pretrained `cyto2`) |
| `ultrack-cellpose-macos.yaml` | `ultrack-cell-tracking-local` | The same Cellpose workflow on an Apple-silicon laptop | Ultrack 0.8.0, Cellpose 3.1.1.3 |
| `ctc-evaluation.yaml` | `cell-tracking-ctc-evaluation` | Scoring results with the official CTC metrics | Python 3.12, py-ctcmetrics 1.3.3 |
| `embedtrack.yaml` | `embedtrack` | EmbedTrack inference and training (exported from the working cluster environment) | Python 3.10, PyTorch 2.5.1 with CUDA 12.1 |

KIT-GE (3) uses environments created inside its own cloned repositories; see
[KIT-GE (3) setup](../docs/kit-ge-3/setup.md). Setup steps for each Ultrack
environment are in [Ultrack setup](../docs/ultrack/ultrack-setup.md) and
[`scripts/README.md`](../scripts/README.md).
