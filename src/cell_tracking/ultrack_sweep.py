"""Run Ultrack on existing instance labels for a parameter sweep."""

from pathlib import Path

import numpy as np


def track_labels_with_ultrack(
    labels: np.ndarray,
    working_dir: Path,
    max_distance: float,
    min_area: int,
    max_area: int,
    min_frontier: float,
    n_workers: int,
):
    """Track a 2D instance-label stack with Ultrack.

    Args:
        labels: Instance labels shaped (T, Y, X), for example Cellpose masks.
            Each nonzero value is one object in that frame; 0 is background.
        working_dir: Folder for Ultrack's database. Created if missing.
        max_distance: Largest distance in pixels that an object may move
            between frames and still be linked.
        min_area: Smallest segment area in pixels that Ultrack keeps.
        max_area: Largest segment area in pixels that Ultrack keeps.
        min_frontier: Boundary strength below which Ultrack may merge touching
            labels into one candidate segment. 0.5 keeps most labels separate.
        n_workers: Number of worker processes for segmentation and linking.

    Returns:
        The Ultrack ``Tracker`` after tracking, ready for ``to_ctc`` or
        ``to_tracks_layer``.

    Raises:
        ModuleNotFoundError: If Ultrack is not installed in this environment.
    """
    try:
        from ultrack import MainConfig, Tracker
    except ModuleNotFoundError as error:
        raise ModuleNotFoundError(
            "Ultrack is required. Activate the environment created from "
            "environments/ultrack.yaml."
        ) from error

    working_dir.mkdir(parents=True, exist_ok=True)

    config = MainConfig()
    config.data_config.working_dir = str(working_dir)
    config.segmentation_config.min_area = min_area
    config.segmentation_config.max_area = max_area
    config.segmentation_config.min_frontier = min_frontier
    config.segmentation_config.n_workers = n_workers
    config.linking_config.max_distance = max_distance
    config.linking_config.n_workers = n_workers

    tracker = Tracker(config)
    tracker.track(labels=labels)
    return tracker
