# AI for Cell Tracking

## Project Background

Time-lapse microscopy allows scientists to observe how cells move, divide,
and change over time. Manual tracking is labor-intensive, and the performance
of automated methods can vary substantially across imaging conditions and
biological samples.

This Data Science Clinic project will evaluate open-source cell-tracking
methods using annotated datasets from the Cell Tracking Challenge and apply
promising approaches to UChicago stem-cell time-lapse microscopy data.

## Project Goals

1. Reproduce representative published results on selected CTC datasets.
2. Evaluate the sensitivity of each method to important parameters.
3. Apply promising methods to UChicago 2D and 3D live-cell data.
4. Assess performance through benchmark metrics, visual review, and limited
   manual annotation where feasible.
5. Deliver reproducible workflows and practical recommendations.

## Contributors

| Name | Role |
| --- | --- |
| Khadija Lawal Shuaib | Student |
| Sarah Whitney | Student |
| Erick Vazquez Torres | Student |
| Liya Ding | Mentor, UChicago DSI |
| Olivia Yang | Teaching assistant |

## Getting started

### Prerequisites (manual steps)

These cannot be automated and must be in place before anything runs:

1. A DSI cluster account with Slurm and GPU access. The GPU workflows run on the cluster.
2. Access to the approved project data directory. The UChicago movies are confidential
   and never leave it; see [`DataPolicy.md`](DataPolicy.md) and [UChicago data](docs/uchicago-data.md).
3. Cell Tracking Challenge training datasets downloaded from
   [celltrackingchallenge.net](https://celltrackingchallenge.net/2d-datasets/) into
   `<CTC_ROOT>/ctc/<dataset>`, as described in [Datasets](docs/datasets.md).
4. For KIT-GE (3) tracking only: a Gurobi licence configured on the cluster
   ([KIT-GE (3) setup](docs/kit-ge-3/setup.md)).
5. For the manual annotation step only: a laptop with a display to run napari
   ([annotation README](scripts/annotation/README.md)).

### Setup

From a fresh clone, at the repository root:

```bash
git clone https://github.com/dsi-rse/clinic-2026-cell-tracking.git
cd clinic-2026-cell-tracking

# Record the approved data and run locations (this copy is ignored by Git).
cp config/data_paths.example.yaml config/data_paths.yaml

# Create the environment for the workflow you want (see environments/README.md),
# then install the project's shared code into it.
micromamba create --file environments/ultrack.yaml
micromamba activate cell-tracking-ultrack
python -m pip install -e .
```

The Cellpose 3 environment is the one exception: use `export PYTHONPATH="$PWD/src"`
instead of `pip install -e .`, for the reason given in [`scripts/README.md`](scripts/README.md).
In the commands below, `<CTC_ROOT>` is the shared project data root and
`<ULTRACK_RUN_ROOT>` / `<RUN_ROOT>` are output folders inside the approved run location.

### Running the workflows

Each workflow starts with a small check (a few frames) before a full run.

| Workflow | Entry point | Instructions |
| --- | --- | --- |
| Tracking pipeline on a new movie | `make run-pipeline MOVIE=... OUT=...` | [Run the tracking pipeline on a new movie](#run-the-tracking-pipeline-on-a-new-movie) |
| Ultrack 2D benchmarks (watershed, Cellpose, StarDist, ensemble) | `scripts/ultrack/run_2d_benchmark.py`, `run_2d_ensemble.py` | [`scripts/README.md`](scripts/README.md) |
| Ultrack 2D parameter experiments | `make segmentation-parameters ARGS="..."` | [Runner guide](docs/ultrack/segmentation-parameter-runner.md) |
| Ultrack 3D (Cellpose then tracking) | `scripts/ultrack/run_3d_cellpose.py`, `track_3d_labels.py` | [`scripts/ultrack/README.md`](scripts/ultrack/README.md) |
| EmbedTrack pretrained inference | `sbatch jobs/embedtrack_run_pretrained.sh` | [`scripts/README.md`](scripts/README.md#embedtrack-pretrained-inference) |
| KIT-GE (3) segmentation, tracking and scoring | `cd jobs && bash full_job.sh <dataset>` | [KIT-GE (3) setup](docs/kit-ge-3/setup.md), [evaluation](docs/kit-ge-3/evaluation.md) |
| CLS 2D annotation and Ultrack sweep | `scripts/annotation/*`, `sbatch jobs/ultrack_sweep.sh` | [Annotation README](scripts/annotation/README.md), [CLS runbook](docs/ultrack/cls-2d-annotation.md) |
| Scoring any result in CTC format | `scripts/ultrack/evaluate_ctc_result.py` | [`scripts/README.md`](scripts/README.md#ultrack-ctc-evaluation) |

Every script is listed in the [script index](scripts/README.md#script-index).

### Checks

With the dev dependencies from `pyproject.toml` installed:

```bash
make lint   # ruff check and format check
make test   # unit tests in tests/
pre-commit run --all-files
```

## Run the tracking pipeline on a new movie

The pipeline segments the nuclei in a 2D+time movie with Cellpose and tracks
them with Ultrack, using the settings that tracked best on the hand-corrected
CLS loose-colony crop. It runs on the cluster as two Slurm jobs, submitted with
one command:

```bash
make run-pipeline MOVIE=<movie.tif> OUT=<new run folder>
```

### Tested settings

| Step | Setting | Value |
| --- | --- | --- |
| Segmentation (Cellpose 3.1.1.3) | Model | `nuclei` |
| | Cell-probability threshold | `-0.5` |
| | Flow threshold | `0.4` |
| | Diameter | Automatic |
| Tracking (Ultrack 0.8.0) | `max_distance` (largest move between frames, px) | `60` |
| | `power` | `4` |
| | `disappear_weight` | `-0.001` |
| | `min_area` (px) | `100` |
| | Contour sigma, workers, solver | `4`; 4 segmentation, 1 linking; Gurobi, 4 threads |

These settings come from a nine-run Ultrack sweep on a 20-frame, 1024 × 1024
crop of the Gardel Lab loose-colony movie, scored against a hand-corrected
ground truth. `max_distance=60` gave the best tracking score (TRA 0.933 against
0.912 at the starting value of 40) and the fewest tracking errors (AOGM 1222.5
against 1593.5). The full table is in
[`runs/20261207_ultrack_Gardel_CLS_LooseColony_sweep/scores.md`](runs/20261207_ultrack_Gardel_CLS_LooseColony_sweep/scores.md),
and the Cellpose settings are explained in the
[CLS runbook](docs/ultrack/cls-2d-annotation.md).

The sweep changed one setting at a time on one region. Nuclei in that movie
move about 40–60 px between frames (20-minute interval). For a movie with a
different frame interval or magnification, check `max_distance` first, for
example by also running `MAX_DISTANCE=80`.

### Before you start

1. Create the two environments: `cell-tracking-ultrack-cellpose` from
   `environments/ultrack-cellpose.yaml` (segmentation) and
   `cell-tracking-ultrack` from `environments/ultrack.yaml` (tracking); see
   [`environments/README.md`](environments/README.md). The jobs activate them
   with micromamba.
2. Make sure Gurobi is licensed on the cluster; Ultrack's solver needs it.
3. Save the movie as one TIFF shaped `(T, Y, X)`, such as a maximum projection
   over z.
4. Run `make` from the repository root on a cluster login node.

### Run it

```bash
make run-pipeline MOVIE=<movie.tif> OUT=<new run folder>
```

This submits the segmentation job, then a tracking job that starts only if
segmentation succeeds. Optional settings, added to the same command:

| Option | Meaning | Example |
| --- | --- | --- |
| `FRAMES` | Frame range to keep, end exclusive | `FRAMES="0 20"` |
| `CROP` | Region to keep: top-left x, y, then width and height | `CROP="2048 320 1024 1024"` |
| `GPU` | Run Cellpose on a GPU | `GPU=1` |
| `MAX_DISTANCE`, `POWER`, `DISAPPEAR_WEIGHT`, `MIN_AREA` | Change a tracking setting | `MAX_DISTANCE=80` |
| `TRACK_NAME` | Write tracking to `tracking-<name>` instead of `tracking` | `TRACK_NAME=maxdist80` |
| `SBATCH_ARGS` | Extra Slurm options for both jobs | `SBATCH_ARGS="--time=24:00:00 --mem=128G"` |

For example, this reruns the tested region of the loose-colony movie:

```bash
make run-pipeline \
    MOVIE=$AMANDA_DATA_ROOT/MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif \
    OUT=$RUN_ROOT/cls-x2048-y0320 FRAMES="0 20" CROP="2048 320 1024 1024"
```

The two steps can also be submitted on their own: `make segment MOVIE=... OUT=...`
and, once it has finished, `make track OUT=...`. To retrack the same labels
with another setting, give the run a name so it gets its own folder:
`make track OUT=... MAX_DISTANCE=80 TRACK_NAME=maxdist80` writes to
`OUT/tracking-maxdist80`.

The job scripts are [`jobs/pipeline_segment.sbatch`](jobs/pipeline_segment.sbatch)
and [`jobs/pipeline_track.sbatch`](jobs/pipeline_track.sbatch). Their resource
requests (segmentation 8 CPUs, 32 GB, 6 h; tracking 4 CPUs, 64 GB, 12 h) are
starting points: the settings were tested on 1024 × 1024 frames, and a full
4084 × 4084 frame is 16 times larger. Crop the movie or raise the requests with
`SBATCH_ARGS` for large movies.

### Outputs

| Path in `OUT` | Contents |
| --- | --- |
| `frames/` | The movie split into `t000.tif`, `t001.tif`, ... |
| `segmentation/input_labels/` | Cellpose instance labels, one `mask###.tif` per frame |
| `tracking/01_RES/` | Tracking result in Cell Tracking Challenge format: `mask###.tif` and the lineage file `res_track.txt` |
| `tracking/tracks.csv` | One row per tracked nucleus per frame |
| `segmentation/run_report.json`, `tracking/run_report.json` | Settings, package versions and run times |
| `logs/` | Slurm output of both jobs |

To check the result by eye, render an overlay movie with
[`scripts/ultrack/render_ctc_overlay.py`](scripts/README.md#ctc-overlay-movie).
If the movie has a hand-corrected ground truth in CTC format, score it in the
`cell-tracking-ctc-evaluation` environment:

```bash
make evaluate GT=<01_GT folder> RES=<OUT>/tracking/01_RES
```

## Data

| Data | Source | In Git? |
| --- | --- | --- |
| Cell Tracking Challenge training datasets (e.g. Fluo-N2DL-HeLa, Fluo-N2DH-GOWT1, Fluo-C3DL-MDA231) | Public downloads from the [Cell Tracking Challenge](https://celltrackingchallenge.net/); see [Datasets](docs/datasets.md) | No, stored under `<CTC_ROOT>` on the cluster |
| UChicago stem-cell time-lapse movies | Provided by the partner lab for this project; see [UChicago data](docs/uchicago-data.md) | No, confidential, stays in the approved directory |
| CLS loose-colony ground truth | Created in this project by correcting Cellpose and Ultrack output by hand in napari; see the [CLS runbook](docs/ultrack/cls-2d-annotation.md) | No, stays on the cluster |
| Run records (scores, metadata, job logs) | Written by the project's runs | Yes, in [`runs/`](runs/README.md) |

## Repository structure

| Path | Contents |
| --- | --- |
| `src/cell_tracking/` | Shared Python package: CTC input/output, Ultrack helpers, evaluation and visualization functions |
| `scripts/` | Runnable command-line scripts, grouped by method; indexed in [`scripts/README.md`](scripts/README.md) |
| `notebooks/` | Notebooks that demonstrate the analyses; see [`notebooks/README.md`](notebooks/README.md) |
| `jobs/` | Slurm job scripts for the cluster (`.sh` and `.sbatch`) |
| `environments/` | Conda/micromamba recipes, one per workflow; see [`environments/README.md`](environments/README.md) |
| `config/` | Path template and generated experiment plans; see [`config/README.md`](config/README.md) |
| `runs/` | One small record per experiment; see [`runs/README.md`](runs/README.md) |
| `docs/` | Project, method and results documentation; see [`docs/README.md`](docs/README.md) |
| `tests/` | Unit tests run with `pytest` |
| `external/` | Untracked clones of third-party method repositories; see [`external/README.md`](external/README.md) |
| `output/` | Untracked local outputs; ignored by Git |

Files at the root:

| File | Purpose |
| --- | --- |
| `pyproject.toml` | Package metadata, dependencies and ruff/pytest settings |
| `Makefile` | `make run-pipeline` (with `segment`, `track` and `evaluate`), `make lint`, `make test` and `make segmentation-parameters` |
| `.pre-commit-config.yaml` | Ruff lint and format hooks run before each commit |
| `.github/` | CI workflow (pre-commit and pytest on pull requests) and the clinic issue template |
| `.devcontainer/` | VS Code dev container settings |
| `.env.example` | Template for optional local settings read by the Makefile |
| `DataPolicy.md` | Clinic rules for confidential and non-confidential data |
| `AGENTS.md`, `CLAUDE.md` | Clinic instructions for coding assistants used on this repo |
| `LICENSE` | Licence for the project code |

## Development process

- Open a GitHub issue for each task and work on a branch named after it.
- Open a pull request to `main`; CI runs `pre-commit` and `pytest`. A task is complete
  when its pull request is merged, after which the branch is deleted.
- Keep branches no more than a day behind `main`.
- Large outputs, private cluster paths and confidential data stay out of Git; commit
  only code, documentation and small run records ([reproducibility standards](docs/reproducibility.md)).

## Documentation

Start with the [documentation index](docs/README.md). Key pages:

1. [Project scope](docs/project-scope.md)
2. [Cell Tracking Challenge overview](docs/ctc-overview.md)
3. [Datasets](docs/datasets.md)
4. [Candidate methods](docs/methods.md)
5. [Evaluation and annotation](docs/evaluation.md)
6. [Reproducibility standards](docs/reproducibility.md)
7. [UChicago data access](docs/uchicago-data.md)
8. [Ultrack experiment results](docs/ultrack/ultrack-results.md)
9. [CLS 2D annotation runbook](docs/ultrack/cls-2d-annotation.md)
