# Notebooks

Short notebooks that demonstrate the analyses. Reusable code lives in
`src/cell_tracking/`; the notebooks import it, so install the project in the
active environment first (`python -m pip install -e .`).

| Notebook | Environment | What it shows |
| --- | --- | --- |
| [`verify_ctc_dataset_structure.ipynb`](verify_ctc_dataset_structure.ipynb) | `cell-tracking-ultrack` | Folder layout, file counts, TIFF metadata and lineage files of the three CTC datasets |
| [`ultrack/01_hela_raw_to_tracks.ipynb`](ultrack/01_hela_raw_to_tracks.ipynb) | `cell-tracking-ultrack` | Exploratory five-frame HeLa run from raw-image foreground and contours |
| [`ultrack/02_hela_stardist_benchmark.ipynb`](ultrack/02_hela_stardist_benchmark.ipynb) | `cell-tracking-ultrack-stardist` | StarDist-to-Ultrack HeLa benchmark for sequence 01 or 02 |
| [`ultrack/03_mda231_raw_to_tracks.ipynb`](ultrack/03_mda231_raw_to_tracks.ipynb) | `cell-tracking-ultrack` | Exploratory three-frame 3D MDA231 run from raw-image foreground and contours |
| [`ultrack/03_mda231_seq01_benchmark.ipynb`](ultrack/03_mda231_seq01_benchmark.ipynb) | `cell-tracking-ultrack` | How to run and check the authors' published MDA231 U-Net workflow |
| [`embedtrack/embedtrack_pretrained_eval.ipynb`](embedtrack/embedtrack_pretrained_eval.ipynb) | `embedtrack` | Pretrained EmbedTrack SEG and TRA scores on GOWT1 and HeLa |

Each notebook lists the environment variables it needs (such as `CTC_ROOT` and
`ULTRACK_RUN_ROOT`) at the top. Set them before starting the kernel, then use
Run All. The data stays on the cluster, so the notebooks run there.
See [`ultrack/README.md`](ultrack/README.md) for the Ultrack workflow order.

Do not embed large image arrays or outputs in committed notebooks. Clear bulky
outputs before committing.
