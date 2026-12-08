# Documentation

All project documentation is Markdown. Start with the project-level pages, then
the method folders.

## Project

| Page | What it covers |
| --- | --- |
| [project-scope.md](project-scope.md) | Research question, deliverables and milestones |
| [ctc-overview.md](ctc-overview.md) | The Cell Tracking Challenge: datasets, annotations and metrics |
| [datasets.md](datasets.md) | Which CTC datasets were chosen, why, and where they are stored |
| [uchicago-data.md](uchicago-data.md) | Access and handling rules for the UChicago stem-cell movies |
| [methods.md](methods.md) | Candidate tracking methods and how they were chosen |
| [evaluation.md](evaluation.md) | Metrics and the manual annotation plan |
| [reproducibility.md](reproducibility.md) | Run-record and naming standards for experiments |
| [PYTHON_DEVELOPMENT_GUIDELINES.md](PYTHON_DEVELOPMENT_GUIDELINES.md) | Course-provided coding guidelines (referenced by `AGENTS.md`) |

## Ultrack (`ultrack/`)

| Page | What it covers |
| --- | --- |
| [ultrack-setup.md](ultrack/ultrack-setup.md) | Cluster and laptop environments and smoke tests |
| [ultrack-reproducibility.md](ultrack/ultrack-reproducibility.md) | How the benchmark runs were set up so they can be repeated |
| [ultrack-benchmarks.md](ultrack/ultrack-benchmarks.md) | Published Ultrack benchmark values used for comparison |
| [ultrack-results.md](ultrack/ultrack-results.md) | Completed Ultrack experiments and their interpretation |
| [initial-subset-results.md](ultrack/initial-subset-results.md) | First end-to-end run on a five-frame HeLa subset |
| [ultrack-parameter-reference.md](ultrack/ultrack-parameter-reference.md) | Every Ultrack and segmentation parameter the project uses |
| [ultrack-parameter-analysis.md](ultrack/ultrack-parameter-analysis.md) | Preprocessing comparisons and parameter sensitivity |
| [segmentation-parameter-runner.md](ultrack/segmentation-parameter-runner.md) | How to run the 2D parameter experiments |
| [cell_region_selection_for_annotation.md](ultrack/cell_region_selection_for_annotation.md) | How the CLS crop for manual annotation was chosen |
| [cls-2d-annotation.md](ultrack/cls-2d-annotation.md) | Runbook for building and scoring against the CLS 2D annotation |
| [gardel-max-distance-sweep.md](ultrack/gardel-max-distance-sweep.md) | Ultrack `max_distance` sweep on a Gardel loose-colony crop |

## KIT-GE (3) (`kit-ge-3/`)

| Page | What it covers |
| --- | --- |
| [setup.md](kit-ge-3/setup.md) | Cluster setup, environments, errors and fixes for the KIT-GE (3) pipeline |
| [evaluation.md](kit-ge-3/evaluation.md) | Evaluation with py-ctcmetrics and the HeLa reproduction results |

EmbedTrack setup and results are recorded in [`scripts/README.md`](../scripts/README.md)
and the EmbedTrack run folders in [`runs/`](../runs/README.md).

## Images

Figures are committed PNGs made by the project's scripts and notebooks.

| Image | Shows | Used in |
| --- | --- | --- |
| `images/foreground-contours.png` | Foreground and contour maps made from raw HeLa intensities | initial-subset-results.md |
| `images/gold-boundaries-overlay.png` | Gold segmentation boundaries over the raw HeLa frame | initial-subset-results.md |
| `images/ultrack-labels-over-rows.png` | Ultrack labels across the subset frames | initial-subset-results.md |
| `images/foreground-contours-gold-comparison.png` | HeLa frames 12–15: raw image, manually annotated gold pixels and detected foreground | Not referenced yet |
| `images/ultrack-input-labels-preview.png` | Preview of the label inputs given to Ultrack | ultrack-setup.md |
| `images/gowt1-t000-raw-hole-filling-example.png` | GOWT1 frame 0 raw image used for the hole-filling example | ultrack-parameter-analysis.md |
| `images/gowt1-seq01-t000-plain-watershed-labels.png` | Plain watershed labels on GOWT1 frame 0 | ultrack-parameter-analysis.md |
| `images/gowt1-seq01-t000-plain-watershed-ultrack-output.png` | Ultrack output from plain watershed labels | ultrack-parameter-analysis.md |
| `images/gowt1-seq01-t000-holefilled-watershed-ultrack-output.png` | Ultrack output after watershed hole filling | ultrack-parameter-analysis.md |
| `ultrack/images/region-selection-overview.png` | Frame 10 with candidate crops and divisions marked | cell_region_selection_for_annotation.md |
| `ultrack/images/recommended_crop_divisions.png` | The recommended annotation crop with its divisions | cell_region_selection_for_annotation.md |
| `ultrack/images/cellpose-baseline-overlay-frame0.png` | Baseline Cellpose masks over CLS frame 0 | Not referenced yet |
| `ultrack/images/cellpose-minus1-side-by-side-frame0.png` | Raw CLS frame 0 beside the Cellpose masks from the threshold −1 rerun | Not referenced yet |
| `ultrack/images/cellpose-threshold-lost-mask-frame0.png` | A dim nucleus segmented at threshold 0 but lost at threshold −1, frame 0 | Not referenced yet |
