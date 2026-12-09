"""Load raw CTC frames and build Ultrack foreground and contour inputs.

These helpers are shared by the Ultrack notebooks. They work for 2D frames
shaped ``(Y, X)`` and 3D volumes shaped ``(Z, Y, X)``.
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import tifffile

from cell_tracking.ctc_io import extract_frame_number


def require_env_paths(names: list[str]) -> dict[str, Path]:
    """Read directory paths from environment variables.

    Args:
        names: Environment variable names that must be set, such as
            ``CTC_ROOT``.

    Returns:
        A mapping from each name to its expanded path.

    Raises:
        RuntimeError: If any variable is unset. Set it and restart the kernel.
    """
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Set these variables and restart the kernel: {missing}")
    paths = {name: Path(os.environ[name]).expanduser() for name in names}
    for name, path in paths.items():
        print(f"{name}: {path}")
    return paths


def run_paths(
    dataset: str, sequence: str, run_name: str, extra_env: tuple[str, ...] = ()
) -> dict[str, Path]:
    """Build the input and output folders for one notebook run.

    Reads ``CTC_ROOT`` and ``ULTRACK_RUN_ROOT`` (plus any ``extra_env``
    variables) with :func:`require_env_paths`.

    Args:
        dataset: CTC dataset name, such as ``Fluo-N2DL-HeLa``.
        sequence: CTC sequence, such as ``01``.
        run_name: Name of this run's folder under ``ULTRACK_RUN_ROOT``.
        extra_env: Other environment variables the notebook needs, such as
            ``KERAS_HOME``.

    Returns:
        ``raw`` (raw frames), ``gt_seg`` (gold segmentation) and ``run_dir``
        (this run's output folder), plus one entry per ``extra_env`` name.
    """
    env = require_env_paths(["CTC_ROOT", "ULTRACK_RUN_ROOT", *extra_env])
    dataset_root = env["CTC_ROOT"] / "ctc" / dataset
    paths = {
        "raw": dataset_root / sequence,
        "gt_seg": dataset_root / f"{sequence}_GT" / "SEG",
        "run_dir": env["ULTRACK_RUN_ROOT"] / run_name,
    }
    paths.update({name: env[name] for name in extra_env})
    return paths


def load_raw_frames(
    raw_dir: Path,
    frame_start: int = 0,
    frame_stop: int | None = None,
) -> tuple[np.ndarray, list[int]]:
    """Load raw ``t*.tif`` frames whose frame numbers fall in a range.

    Args:
        raw_dir: CTC raw sequence folder, such as ``<dataset>/01``.
        frame_start: First frame number to load.
        frame_stop: Frame number to stop before (exclusive). ``None`` loads
            every frame from ``frame_start`` onwards.

    Returns:
        The stacked frames shaped ``(T, ...)`` and their frame numbers.

    Raises:
        FileNotFoundError: If ``raw_dir`` does not exist.
        ValueError: If frames are missing from a bounded range or the frames
            do not share one shape.
    """
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw image directory does not exist: {raw_dir}")
    last = float("inf") if frame_stop is None else frame_stop
    raw_paths = [
        path
        for path in sorted(raw_dir.glob("t*.tif"))
        if frame_start <= extract_frame_number(path, "t") < last
    ]
    if not raw_paths:
        raise ValueError("The selected frame range contains no raw images.")
    if frame_stop is not None and len(raw_paths) != frame_stop - frame_start:
        raise ValueError(
            f"Expected {frame_stop - frame_start} raw frames, found {len(raw_paths)}."
        )

    frames = [tifffile.imread(path) for path in raw_paths]
    shapes = {frame.shape for frame in frames}
    if len(shapes) != 1:
        raise ValueError(f"Raw frames do not all have the same shape: {shapes}")

    images = np.stack(frames)
    frame_numbers = [extract_frame_number(path, "t") for path in raw_paths]
    print(f"Files: {raw_paths[0].name} to {raw_paths[-1].name}")
    print(f"Array shape: {images.shape}, dtype: {images.dtype}")
    print(f"Intensity range: {images.min()} to {images.max()}")
    return images, frame_numbers


def raw_to_ultrack_inputs(
    images: np.ndarray,
    foreground_sigma: float,
    remove_hist_mode: bool,
    min_foreground: float,
    contour_sigma: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Build Ultrack foreground and contour maps from raw intensities.

    Each frame is processed on its own, so the filters do not smooth across
    time. Ground truth is never used.

    Args:
        images: Raw frames shaped ``(T, Y, X)`` or ``(T, Z, Y, X)``.
        foreground_sigma: Background-estimation scale for Ultrack's
            ``detect_foreground``.
        remove_hist_mode: Whether ``detect_foreground`` removes the most common
            intensity before thresholding.
        min_foreground: Extra minimum foreground intensity after smoothing.
        contour_sigma: Gaussian smoothing used by Ultrack's ``robust_invert``.

    Returns:
        A boolean foreground array and a float32 contour array, both shaped
        like ``images``.
    """
    from ultrack.imgproc import detect_foreground, robust_invert

    foreground = np.stack(
        [
            np.asarray(
                detect_foreground(
                    frame,
                    sigma=foreground_sigma,
                    remove_hist_mode=remove_hist_mode,
                    min_foreground=min_foreground,
                )
            )
            for frame in images
        ]
    ).astype(bool)
    contours = np.stack(
        [np.asarray(robust_invert(frame, sigma=contour_sigma)) for frame in images]
    ).astype(np.float32)

    if foreground.shape != images.shape or contours.shape != images.shape:
        raise ValueError("Raw, foreground, and contour shapes must match.")
    return foreground, contours


def labels_to_ultrack_inputs(
    labels: np.ndarray, sigma: float
) -> tuple[np.ndarray, np.ndarray]:
    """Convert instance labels to Ultrack foreground and contour maps.

    Args:
        labels: Instance labels shaped ``(T, Y, X)``.
        sigma: Smoothing passed to Ultrack's ``labels_to_contours``.

    Returns:
        A boolean foreground array and a float32 contour array.
    """
    from ultrack.utils import labels_to_contours

    foreground, contours = labels_to_contours(labels, sigma=sigma)
    return np.asarray(foreground).astype(bool), np.asarray(contours).astype(np.float32)


def summarize_ultrack_inputs(
    frame_numbers: list[int],
    foreground: np.ndarray,
    contours: np.ndarray,
) -> pd.DataFrame:
    """Summarize the foreground fraction and contour range of each frame.

    Args:
        frame_numbers: Frame number of each entry along the first axis.
        foreground: Boolean foreground maps shaped ``(T, ...)``.
        contours: Contour maps with the same shape.

    Returns:
        One row per frame, rounded to three decimal places.
    """
    spatial_axes = tuple(range(1, foreground.ndim))
    summary = pd.DataFrame(
        {
            "frame": frame_numbers,
            "foreground fraction": foreground.mean(axis=spatial_axes),
            "contour minimum": contours.min(axis=spatial_axes),
            "contour maximum": contours.max(axis=spatial_axes),
            "contour mean": contours.mean(axis=spatial_axes),
        }
    )
    return summary.round(3)


def count_labels_per_frame(
    labels: np.ndarray, frame_numbers: list[int]
) -> dict[int, int]:
    """Count the non-background labels in each frame.

    Args:
        labels: Instance labels shaped ``(T, ...)``.
        frame_numbers: Frame number of each entry along the first axis.

    Returns:
        A mapping from frame number to object count.
    """
    return {
        frame: int(np.count_nonzero(np.unique(frame_labels)))
        for frame, frame_labels in zip(frame_numbers, labels)
    }


def save_label_frames(
    labels: np.ndarray, frame_numbers: list[int], output_dir: Path
) -> None:
    """Save each frame's labels as ``mask<frame>.tif`` in uint16.

    Args:
        labels: Instance labels shaped ``(T, ...)``.
        frame_numbers: Frame number of each entry along the first axis.
        output_dir: Folder to write into; created if needed.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    for frame, frame_labels in zip(frame_numbers, labels):
        tifffile.imwrite(
            output_dir / f"mask{frame:03d}.tif", frame_labels.astype(np.uint16)
        )
    print(f"Saved {len(frame_numbers)} label frames to: {output_dir}")
