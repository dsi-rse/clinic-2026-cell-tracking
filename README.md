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
| Khadija Lawal Shuaib | Student: Ultrack benchmarks, parameter studies, CLS 2D annotation |
| Sarah Whitney | Student: EmbedTrack, Ultrack `max_distance` sweep |
| Erick Vazquez Torres | Student: KIT-GE (3), CLS data annotations |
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
| `Makefile` | `make lint`, `make test` and `make segmentation-parameters` |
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
