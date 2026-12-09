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
6. For the Docker checks only: Docker Desktop, and one 2D CTC training dataset in `data/ctc/`
   (see [Docker](#docker-tests-checks-and-cpu-steps)).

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

### Docker (tests, checks and CPU steps)

The Docker image runs the code checks, the unit tests and the steps of the
workflow that need no GPU, on any computer. Segmentation and tracking need a
GPU and run on the DSI cluster; see
[Run the tracking pipeline on a new movie](#run-the-tracking-pipeline-on-a-new-movie).

**Prerequisites**

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- A 2D CTC **training** dataset, which should be downloaded from the
  [CTC 2D datasets page](https://celltrackingchallenge.net/2d-datasets/),
  unzipped so that `data/ctc/<dataset>/<sequence>_GT` and `.../<sequence>_ST` exist
  (team members can copy it from the project's CTC data folder on the cluster).
  The demo uses Fluo-N2DH-GOWT1 by default; any other 2D training dataset 
  works with `CTC_DATA=` (see below). `data/` is ignored by Git.

**Get the data** (from the repository root). Download a 2D training dataset, unzip it, 
and place its folder in `data/ctc`, for example:

```bash
mkdir -p data/ctc
cp -r ~/Downloads/Fluo-N2DH-GOWT1 data/ctc
ls data/ctc/Fluo-N2DH-GOWT1      # should list 01, 01_GT, 01_ST, 02, 02_GT, 02_ST
```

**Run** (from the repository root)

```bash
make docker-build    # build the image (once)
make docker-test     # code checks and unit tests
make docker-demo    # CPU steps of the workflow on data/ctc/Fluo-N2DH-GOWT1, sequence 01
```

`make docker-demo` works with any 2D CTC training dataset. To choose another dataset 
or sequence, use the following format:

```bash
make docker-demo CTC_DATA=data/ctc/<dataset> SEQ=<sequence>
# for example: make docker-demo CTC_DATA=data/ctc/Fluo-N2DL-HeLa SEQ=02
```

It measures how far cells move in the reference tracking annotation, scores the CTC
silver-truth segmentation without tracking (the way Cellpose alone is scored) and
saves the scores to `output/docker-demo/<dataset>_<sequence>/silver_truth/evaluation/`.
For GOWT1 sequence 01 the demo should give DET 0.998, SEG 0.932, TRA 0.869 and OP_CTB 0.901.
These scores check that the demo reproduces; they are not results of our pipeline.

## Run the tracking pipeline on a new movie

The pipeline segments the nuclei in a 2D+time movie with Cellpose and tracks
them with Ultrack, using the settings that tracked best on the hand-corrected
CLS loose-colony crop. It runs on the cluster as two Slurm jobs. After a
one-time setup ([First run](#first-run)), a new movie takes two commands:

```bash
make check MOVIE=<movie.tif> OUT=<new run folder>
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

### First run

Run every command from the repository root on a cluster login node.

1. **Get access.** You need a DSI cluster account, read access to the folder
   that holds the movie, and a Gurobi academic WLS licence saved as
   `~/gurobi.lic` (Ultrack's solver needs it; see
   [Configure Gurobi](docs/ultrack/ultrack-setup.md#configure-gurobi-for-cluster-use)).
   Then clone this repository on the cluster.

2. **Create the environments.**

   ```bash
   make setup
   ```

   This lists the three environments the pipeline uses (Cellpose, Ultrack,
   scoring) and asks before creating each missing one, because each takes
   10–20 minutes. `make setup YES=1` creates them all without asking.
   It also downloads the Cellpose `nuclei` model, because compute nodes may
   not be able to download it during a job. Environments that already exist
   are left as they are.

3. **Say which movie to track.** The movie must be one TIFF shaped
   `(T, Y, X)`, such as a maximum projection over z. `OUT` is a new folder for
   this run's results. Either add the settings to each command, as in the
   steps below, or write them once in `.env`:

   ```bash
   cp .env.example .env
   # then edit .env, without quotes, for example:
   # MOVIE=/path/to/movie.tif
   # OUT=/path/to/new/run/folder
   ```

4. **Check that everything is in place.**

   ```bash
   make check MOVIE=<movie.tif> OUT=<new run folder>
   ```

   This checks micromamba and Slurm, the environments, the Cellpose model,
   the Gurobi licence, the movie's shape and that `OUT` is unused, without
   submitting anything. Each problem is printed with its fix:

   ```text
   Environments
     ✓ cell-tracking-ultrack-cellpose
     ✗ cell-tracking-ultrack is missing
         fix: run 'make setup'
   ```

5. **Submit the pipeline.**

   ```bash
   make run-pipeline MOVIE=<movie.tif> OUT=<new run folder>
   ```

   This repeats the checks, then submits the segmentation job and a tracking
   job that starts only once segmentation has succeeded.

6. **Follow the jobs.**

   ```bash
   squeue -u $USER          # pipeline-segment runs first, then pipeline-track
   tail -f <OUT>/logs/*.out
   ```

   Each log ends with `Segmentation complete` or `Tracking complete`.

7. **Find the results** in `OUT` (see [Outputs](#outputs)). The tracks are in
   `OUT/tracking/01_RES`.

For example, this reruns the tested region of the loose-colony movie:

```bash
make run-pipeline \
    MOVIE=$AMANDA_DATA_ROOT/MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif \
    OUT=$RUN_ROOT/cls-x2048-y0320 FRAMES="0 20" CROP="2048 320 1024 1024"
```

### Options

Add any of these to the `make` command (or to `.env`, without quotes):

| Option | Meaning | Example |
| --- | --- | --- |
| `FRAMES` | Frame range to keep, end exclusive | `FRAMES="0 20"` |
| `CROP` | Region to keep: top-left x, y, then width and height | `CROP="2048 320 1024 1024"` |
| `GPU` | Run Cellpose on a GPU | `GPU=1` |
| `MAX_DISTANCE`, `POWER`, `DISAPPEAR_WEIGHT`, `MIN_AREA` | Change a tracking setting | `MAX_DISTANCE=80` |
| `TRACK_NAME` | Write tracking to `tracking-<name>` instead of `tracking` | `TRACK_NAME=maxdist80` |
| `SBATCH_ARGS` | Extra Slurm options for both jobs | `SBATCH_ARGS="--time=24:00:00 --mem=128G"` |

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
scoring environment:

```bash
micromamba activate cell-tracking-ctc-evaluation
make evaluate GT=<01_GT folder> RES=<OUT>/tracking/01_RES
```

### Check the setup against a known result

To confirm the tracking step reproduces the tested result, track the saved
Cellpose labels from the CLS sweep again and score them. This needs access to
the project's run folders and the CLS ground truth (version 2). Use the same
three folders the sweep job used (`RAW_DIR`, `SOURCE_SWEEP` and `GT_DIR` in
[the sweep job](jobs/ultrack_cls_loosecolony_x2048_y0320_1024x1024_t000-019_sweep.sbatch)):

```bash
OUT=$RUN_ROOT/pipeline-check
mkdir -p $OUT/segmentation
ln -s $RAW_DIR $OUT/frames
ln -s $SOURCE_SWEEP/cls-frames0-19-ultrack-maxdist40-current/input_labels \
    $OUT/segmentation/input_labels
make track OUT=$OUT
# when the job has finished:
micromamba activate cell-tracking-ctc-evaluation
make evaluate GT=$GT_DIR RES=$OUT/tracking/01_RES
```

The scores should match the sweep's `max_distance=60` run: TRA about 0.933,
OP_CTB about 0.932 and AOGM about 1222.5.

### Troubleshooting

| What you see | Cause | Fix |
| --- | --- | --- |
| `squeue` shows the tracking job as `PD (DependencyNeverSatisfied)` | The segmentation job failed, so tracking will never start | `scancel` the tracking job, read `OUT/logs/pipeline-segment_*.out`, fix the problem, then rerun with a new `OUT` |
| `Cannot activate, prefix does not exist` in a log | An environment is missing | `make setup` |
| `make check`: `OUT ... already holds frames or segmentation` | `OUT` was used before | Choose a new `OUT`, or delete the old one |
| `make check`: `tracking ... already has results` | Tracking already ran in this `OUT` | Add `TRACK_NAME=<new name>` |
| `make check`: Gurobi did not start | The licence is missing, expired or cannot reach Gurobi's server | The message shows Gurobi's own error; see [Configure Gurobi](docs/ultrack/ultrack-setup.md#configure-gurobi-for-cluster-use) |
| `sacct` shows `OUT_OF_MEMORY` or `TIMEOUT` | The movie is larger than the default requests allow | Crop it, or add `SBATCH_ARGS="--mem=128G --time=24:00:00"` |
| Cellpose fails to download a model in the job | Compute nodes cannot reach the internet | Run `make setup` on the login node, or set `CELLPOSE_LOCAL_MODELS_PATH` to a shared model folder |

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
| `data/` | Untracked local datasets for the Docker demo (e.g. `data/ctc/<dataset>`); ignored by Git |

Files at the root:

| File | Purpose |
| --- | --- |
| `pyproject.toml` | Package metadata, dependencies and ruff/pytest settings |
| `Makefile` | Tracking pipeline (`setup`, `check`, `run-pipeline`, `segment`, `track`, `evaluate`), `lint`, `test`, `segmentation-parameters`, and Docker (`docker-build`, `docker-test`, `docker-demo`) |
| `.pre-commit-config.yaml` | Ruff lint and format hooks run before each commit |
| `.github/` | CI workflow (pre-commit and pytest on pull requests) and the clinic issue template |
| `.devcontainer/` | VS Code dev container settings |
| `.env.example` | Template for local settings read by the Makefile, such as `MOVIE` and `OUT` |
| `DataPolicy.md` | Clinic rules for confidential and non-confidential data |
| `AGENTS.md`, `CLAUDE.md` | Clinic instructions for coding assistants used on this repo |
| `LICENSE` | Licence for the project code |
| `Dockerfile` | Docker image for the code checks, tests and CPU-only steps (see [Docker](#docker-tests-checks-and-cpu-steps)) |
| `docker-compose.yaml` | How to run that image with the repository mounted; also used by the dev container |
| `.dockerignore` | Files kept out of the Docker image (data, outputs, `.git`) |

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
