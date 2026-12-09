"""Configure, export and check Ultrack runs from the notebooks.

Also holds the path and command helpers for running the authors' published
MDA231 U-Net submission, which runs outside the notebook on a GPU node.
"""

import shlex
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import tifffile

SUBSET_RUN_MODE = "subset"
FULL_RUN_MODE = "full"


def benchmark_run_settings(
    dataset_prefix: str,
    sequence: str,
    method: str,
    run_mode: str,
    subset_frames: tuple[int, int] = (12, 17),
) -> dict:
    """Choose frames, run name and CTC output folder for a benchmark run.

    A subset run writes ``subset_RES`` so it cannot be mistaken for a complete
    sequence; a full run writes ``<sequence>_RES``.

    Args:
        dataset_prefix: Short dataset name used in run names, such as ``hela``.
        sequence: CTC sequence, ``"01"`` or ``"02"``.
        method: Segmentation method used in run names, such as ``stardist``.
        run_mode: ``"subset"`` for a short check or ``"full"`` for all frames.
        subset_frames: Start and exclusive stop frame for subset runs.

    Returns:
        ``frame_start``, ``frame_stop``, ``run_name`` and ``ctc_output_name``.

    Raises:
        ValueError: If ``run_mode`` is not ``"subset"`` or ``"full"``.
    """
    if run_mode == SUBSET_RUN_MODE:
        start, stop = subset_frames
        span = f"t{start:03d}-{stop - 1:03d}"
        output_name = "subset_RES"
    elif run_mode == FULL_RUN_MODE:
        start, stop, span, output_name = 0, None, "full", f"{sequence}_RES"
    else:
        raise ValueError(f"Unknown run_mode: {run_mode}")
    settings = {
        "frame_start": start,
        "frame_stop": stop,
        "run_name": f"{dataset_prefix}-seq{sequence}-{span}-{method}",
        "ctc_output_name": output_name,
    }
    print(settings)
    return settings


def make_ultrack_config(
    run_dir: Path,
    segmentation_workers: int = 4,
    linking_workers: int = 1,
    solver_threads: int = 4,
    solver_name: str = "GUROBI",
):
    """Create an Ultrack configuration that writes into ``run_dir``.

    The defaults match the tested shared-storage setup: parallel segmentation
    works, but linking needs one worker because SQLite on shared ``/net``
    storage locks under parallel writes.

    Args:
        run_dir: Ultrack working directory; created if needed.
        segmentation_workers: Workers for the segmentation stage.
        linking_workers: Workers for the linking stage.
        solver_threads: Threads for the solver.
        solver_name: Solver used by the tracking stage.

    Returns:
        An ``ultrack.MainConfig``.
    """
    from ultrack import MainConfig

    run_dir.mkdir(parents=True, exist_ok=True)
    config = MainConfig()
    config.data_config.working_dir = run_dir
    config.data_config.n_workers = 1
    config.segmentation_config.n_workers = segmentation_workers
    config.linking_config.n_workers = linking_workers
    config.tracking_config.n_threads = solver_threads
    config.tracking_config.solver_name = solver_name
    print(config)
    return config


def export_ultrack_results(
    tracker, run_dir: Path, ctc_output_name: str
) -> tuple[pd.DataFrame, np.ndarray]:
    """Write tracks, segments and a CTC result for a solved Ultrack run.

    Args:
        tracker: A solved ``ultrack.Tracker``.
        run_dir: Run directory to write into.
        ctc_output_name: CTC result folder name, such as ``01_RES``.

    Returns:
        The track table and the result labels shaped like the input stack.
    """
    tracks, graph = tracker.to_tracks_layer()
    tracks.to_csv(run_dir / "tracks.csv", index=False)
    segments = tracker.to_zarr(store_or_path=run_dir / "segments.zarr", overwrite=True)
    tracker.to_ctc(run_dir / ctc_output_name, overwrite=True)
    print(f"Track rows: {len(tracks)}")
    print(f"Unique tracks: {tracks['track_id'].nunique()}")
    print(f"Lineage graph entries: {len(graph)}")
    print(f"Outputs in: {run_dir} (CTC result: {ctc_output_name})")
    return tracks, np.asarray(segments)


def check_ctc_result(result_dir: Path, expected_frames: int) -> bool:
    """Report whether a CTC result folder is complete.

    Args:
        result_dir: Folder with ``mask*.tif`` files and ``res_track.txt``.
        expected_frames: Number of masks a complete result has.

    Returns:
        ``True`` if the folder holds every mask and a lineage file.
    """
    mask_paths = sorted(result_dir.glob("mask*.tif"))
    track_path = result_dir / "res_track.txt"
    if not result_dir.is_dir():
        print(f"Result directory is not available yet: {result_dir}")
        return False
    if len(mask_paths) != expected_frames:
        print(f"Incomplete: expected {expected_frames} masks, found {len(mask_paths)}.")
        return False
    if not track_path.is_file():
        print(f"Tracking file is missing: {track_path}")
        return False
    lines = track_path.read_text(encoding="utf-8").splitlines()
    shapes = {tifffile.imread(path).shape for path in mask_paths}
    print(f"Masks: {mask_paths[0].name} to {mask_paths[-1].name}")
    print(f"Mask shapes: {shapes}")
    print(f"Lineage rows: {sum(1 for line in lines if line.strip())}")
    return True


def load_result_frame(
    raw_dir: Path, result_dir: Path, frame: int
) -> tuple[np.ndarray, np.ndarray] | None:
    """Load one raw frame and its result mask, if the result exists.

    Args:
        raw_dir: CTC raw sequence folder.
        result_dir: CTC result folder.
        frame: Frame number.

    Returns:
        ``(raw, labels)``, or ``None`` when the mask is not written yet.
    """
    result_path = result_dir / f"mask{frame:03d}.tif"
    if not result_path.is_file():
        print(f"Result mask is not available yet: {result_path}")
        return None
    return tifffile.imread(raw_dir / f"t{frame:03d}.tif"), tifffile.imread(result_path)


@dataclass(frozen=True)
class OfficialSubmission:
    """Paths for one run of the authors' published Ultrack CTC submission.

    Attributes:
        repo: Local clone of ``royerlab/ultrack_CTC_submission``.
        raw_dir: Shared, read-only raw sequence folder.
        staging_root: Private ``DATA_DIR`` the official script reads and writes.
        work_root: Private ``WK_DIR`` for intermediate files.
        result_dir: Where the official script writes the CTC result.
        weights_path: Pretrained checkpoint downloaded by ``download.sh``.
        run_script: Sequence-specific official run script.
    """

    repo: Path
    raw_dir: Path
    staging_root: Path
    work_root: Path
    result_dir: Path
    weights_path: Path
    run_script: Path


def official_submission_paths(
    ctc_root: Path, run_root: Path, repo: Path, dataset: str, sequence: str
) -> OfficialSubmission:
    """Build and print the paths for an official submission run.

    Args:
        ctc_root: Project data root containing the ``ctc`` folder.
        run_root: Private run directory for this reproduction.
        repo: Local clone of the official submission repository.
        dataset: CTC dataset name, such as ``Fluo-C3DL-MDA231``.
        sequence: CTC sequence, such as ``01``.

    Returns:
        The paths.
    """
    staging_root = run_root / "data"
    paths = OfficialSubmission(
        repo=repo,
        raw_dir=ctc_root / "ctc" / dataset / sequence,
        staging_root=staging_root,
        work_root=run_root / "work",
        result_dir=staging_root / dataset / f"{sequence}_RES",
        weights_path=repo / "weights" / f"{dataset}.ckpt",
        run_script=repo / f"{dataset}-{sequence}.sh",
    )
    for name, path in vars(paths).items():
        print(f"{name}: {path}")
    return paths


def check_official_inputs(paths: OfficialSubmission, expected_frames: int) -> None:
    """Check the raw sequence and official repository before a run.

    Args:
        paths: Paths from :func:`official_submission_paths`.
        expected_frames: Number of raw volumes in the sequence.

    Raises:
        FileNotFoundError: If the raw data, repository or run script is missing.
        ValueError: If the raw sequence has the wrong number of volumes.
    """
    for path in (paths.raw_dir, paths.repo):
        if not path.is_dir():
            raise FileNotFoundError(f"Directory does not exist: {path}")
    if not paths.run_script.is_file():
        raise FileNotFoundError(
            f"Official run script does not exist: {paths.run_script}"
        )
    raw_paths = sorted(paths.raw_dir.glob("t*.tif"))
    if len(raw_paths) != expected_frames:
        raise ValueError(
            f"Expected {expected_frames} raw volumes, found {len(raw_paths)}."
        )
    first_volume = tifffile.imread(raw_paths[0])
    print(f"Files: {raw_paths[0].name} to {raw_paths[-1].name}")
    print(f"First volume shape (Z, Y, X): {first_volume.shape}, {first_volume.dtype}")
    print(f"Checkpoint downloaded: {paths.weights_path.is_file()}")


def official_run_commands(paths: OfficialSubmission, sequence: str) -> list[str]:
    """Shell commands that stage the data and run the official script.

    Only the raw sequence is linked into a private staging folder, so the
    official script never writes into the shared CTC directory.

    Args:
        paths: Paths from :func:`official_submission_paths`.
        sequence: CTC sequence, such as ``01``.

    Returns:
        Commands to run in a terminal on an allocated GPU node.
    """
    staged_dataset_dir = paths.result_dir.parent

    def quote(path: Path) -> str:
        """Quote a path for the shell."""
        return shlex.quote(str(path))

    return [
        f"mkdir -p {quote(staged_dataset_dir)}",
        f"mkdir -p {quote(paths.work_root)}",
        f"ln -s {quote(paths.raw_dir)} {quote(staged_dataset_dir / sequence)}",
        f"cd {quote(paths.repo)}",
        "bash download.sh",
        f"DATA_DIR={quote(paths.staging_root)} WK_DIR={quote(paths.work_root)} "
        f"bash {shlex.quote(paths.run_script.name)}",
    ]
