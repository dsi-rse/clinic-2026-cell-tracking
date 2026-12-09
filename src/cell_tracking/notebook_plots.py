"""Figures used by the Ultrack notebooks.

Every function returns its matplotlib figure so the notebook can save it. For
3D data the middle z-slice is shown unless a gold annotation names a slice.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import tifffile
from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from scipy import ndimage as ndi

from cell_tracking.gold_comparison import GoldSlice
from cell_tracking.ultrack_2d import find_label_boundaries

VOLUME_DIMENSIONS = 3
GOLD_COLOR = "cyan"
FOREGROUND_COLOR = "fuchsia"


def middle_plane(image: np.ndarray) -> np.ndarray:
    """Return a 2D image unchanged, or the middle z-slice of a 3D volume."""
    if image.ndim == VOLUME_DIMENSIONS:
        return image[image.shape[0] // 2]
    return image


def _masked(values: np.ndarray, mask: np.ndarray) -> np.ma.MaskedArray:
    """Hide the pixels outside ``mask`` so an overlay shows only the mask."""
    return np.ma.masked_where(~mask, values)


def _clear_ticks(axes: np.ndarray) -> None:
    """Remove tick marks from every axis in a grid."""
    for axis in np.ravel(axes):
        axis.set_xticks([])
        axis.set_yticks([])


def _select(frame_numbers: list[int], display_frames: list[int] | None) -> list[int]:
    """Return the stack positions of the frames to display.

    Falls back to every loaded frame when ``display_frames`` is ``None`` or
    none of its frames were loaded.
    """
    indices = [
        i for i, frame in enumerate(frame_numbers) if frame in (display_frames or [])
    ]
    if not indices:
        if display_frames is not None:
            print(f"None of {display_frames} were loaded; showing every frame.")
        indices = list(range(len(frame_numbers)))
    return indices


def plot_raw_frames(images: np.ndarray, frame_numbers: list[int], title: str) -> Figure:
    """Show each raw frame; 3D volumes also get a maximum-intensity projection.

    Args:
        images: Raw stack shaped ``(T, Y, X)`` or ``(T, Z, Y, X)``.
        frame_numbers: Frame number of each entry along the first axis.
        title: Figure title.

    Returns:
        The figure.
    """
    is_3d = images.ndim == VOLUME_DIMENSIONS + 1
    n_rows = 2 if is_3d else 1
    figure, axes = plt.subplots(
        n_rows, len(images), figsize=(4 * len(images), 4 * n_rows), squeeze=False
    )
    for column, (image, frame) in enumerate(zip(images, frame_numbers)):
        axes[0, column].imshow(middle_plane(image), cmap="gray")
        axes[0, column].set_title(f"Frame {frame:03d}")
        if is_3d:
            axes[0, column].set_title(f"Frame {frame:03d}, middle z-slice")
            axes[1, column].imshow(image.max(axis=0), cmap="gray")
            axes[1, column].set_title(f"Frame {frame:03d}, max projection")
    _clear_ticks(axes)
    figure.suptitle(title, fontsize=14)
    figure.tight_layout()
    return figure


def plot_ultrack_inputs(
    images: np.ndarray,
    foreground: np.ndarray,
    contours: np.ndarray,
    frame_numbers: list[int],
    title: str,
) -> Figure:
    """Show raw image, foreground, contours and foreground overlay per frame.

    Args:
        images: Raw stack.
        foreground: Boolean foreground stack with the same shape.
        contours: Contour stack with the same shape.
        frame_numbers: Frame number of each entry along the first axis.
        title: Figure title.

    Returns:
        The figure.
    """
    figure, axes = plt.subplots(
        len(images), 4, figsize=(18, 4.5 * len(images)), squeeze=False
    )
    for row, index in zip(axes, range(len(images))):
        image = middle_plane(images[index])
        mask = middle_plane(foreground[index]).astype(bool)
        row[0].imshow(image, cmap="gray")
        row[1].imshow(mask, cmap="gray")
        row[2].imshow(middle_plane(contours[index]), cmap="magma")
        row[3].imshow(image, cmap="gray")
        row[3].imshow(_masked(mask, mask), cmap="spring", alpha=0.35)
        titles = ["Raw image", "Detected foreground", "Contour confidence"]
        for axis, axis_title in zip(row, [*titles, "Foreground over raw"]):
            axis.set_title(axis_title)
        row[0].set_ylabel(f"Frame {frame_numbers[index]:03d}", fontsize=12)
    _clear_ticks(axes)
    figure.suptitle(title, fontsize=14)
    figure.tight_layout()
    return figure


def plot_gold_comparison(
    images: np.ndarray,
    foreground: np.ndarray,
    gold_slices: list[GoldSlice],
    title: str,
) -> Figure | None:
    """Show raw image, gold pixels and detected foreground for each annotation.

    Args:
        images: Raw stack.
        foreground: Boolean foreground stack with the same shape.
        gold_slices: Annotations from ``find_gold_slices``.
        title: Figure title.

    Returns:
        The figure, or ``None`` when there are no annotations.
    """
    if not gold_slices:
        print("No gold-segmentation annotations are available.")
        return None
    figure, axes = plt.subplots(
        len(gold_slices), 3, figsize=(14, 4.5 * len(gold_slices)), squeeze=False
    )
    for row, gold in zip(axes, gold_slices):
        image = gold.take(images)
        gold_mask = tifffile.imread(gold.path) > 0
        mask = gold.take(foreground).astype(bool)
        for axis in row:
            axis.imshow(image, cmap="gray")
        gold_colors = ListedColormap([GOLD_COLOR])
        foreground_colors = ListedColormap([FOREGROUND_COLOR])
        row[1].imshow(_masked(gold_mask, gold_mask), cmap=gold_colors, alpha=0.6)
        row[2].imshow(_masked(mask, mask), cmap=foreground_colors, alpha=0.6)
        row[0].set_title("Raw image")
        row[1].set_title("Manually annotated gold pixels")
        row[2].set_title("Detected foreground")
        row[0].set_ylabel(gold.label, fontsize=12)
    _clear_ticks(axes)
    figure.suptitle(title, fontsize=14)
    figure.tight_layout()
    return figure


def plot_boundary_overlay(
    images: np.ndarray,
    foreground: np.ndarray,
    gold_slices: list[GoldSlice],
    title: str,
) -> Figure | None:
    """Draw gold (cyan), foreground (magenta) and shared (yellow) boundaries.

    Args:
        images: Raw stack.
        foreground: Boolean foreground stack with the same shape.
        gold_slices: Annotations from ``find_gold_slices``.
        title: Figure title.

    Returns:
        The figure, or ``None`` when there are no annotations.
    """
    if not gold_slices:
        print("No gold-segmentation annotations are available.")
        return None
    figure, axes = plt.subplots(
        len(gold_slices), 1, figsize=(12, 4 * len(gold_slices)), squeeze=False
    )
    for axis, gold in zip(axes[:, 0], gold_slices):
        image = gold.take(images)
        detected_labels, _ = ndi.label(gold.take(foreground).astype(bool))
        gold_boundary = find_label_boundaries(tifffile.imread(gold.path))
        detected_boundary = find_label_boundaries(detected_labels)
        overlay = np.zeros((*image.shape, 4), dtype=float)
        overlay[detected_boundary] = (1.0, 0.0, 1.0, 0.9)
        overlay[gold_boundary] = (0.0, 1.0, 1.0, 0.9)
        overlay[gold_boundary & detected_boundary] = (1.0, 1.0, 0.0, 1.0)
        axis.imshow(image, cmap="gray")
        axis.imshow(overlay)
        axis.set_title(f"{gold.label}: gold and foreground boundaries")
        axis.axis("off")
    legend_items = [
        Patch(color="cyan", label="Gold boundary"),
        Patch(color="magenta", label="Detected foreground boundary"),
        Patch(color="yellow", label="Boundary overlap"),
    ]
    axes[0, 0].legend(handles=legend_items, loc="upper right")
    figure.suptitle(title, fontsize=14)
    figure.tight_layout()
    return figure


def plot_instance_labels(
    images: np.ndarray,
    labels: np.ndarray,
    frame_numbers: list[int],
    display_frames: list[int] | None = None,
) -> Figure:
    """Show each raw frame beside its instance labels and object count.

    Args:
        images: Raw 2D stack shaped ``(T, Y, X)``.
        labels: Instance labels with the same shape.
        frame_numbers: Frame number of each entry along the first axis.
        display_frames: Frame numbers to show; ``None`` shows every frame.

    Returns:
        The figure.
    """
    indices = _select(frame_numbers, display_frames)
    figure, axes = plt.subplots(
        len(indices), 2, figsize=(10, 4 * len(indices)), squeeze=False
    )
    for row, index in zip(axes, indices):
        frame_labels = labels[index]
        count = np.count_nonzero(np.unique(frame_labels))
        row[0].imshow(images[index], cmap="gray")
        row[0].set_title(f"Frame {frame_numbers[index]}: raw image")
        row[1].imshow(images[index], cmap="gray")
        row[1].imshow(_masked(frame_labels, frame_labels != 0), cmap="tab20", alpha=0.6)
        row[1].set_title(f"Instance labels ({count} objects)")
    _clear_ticks(axes)
    figure.tight_layout()
    return figure


def plot_gold_instances(
    images: np.ndarray, labels: np.ndarray, gold_slices: list[GoldSlice]
) -> Figure | None:
    """Show sparse gold instances beside predicted instances on the same frame.

    Colours only separate label values; they do not show identity across
    panels.

    Args:
        images: Raw stack.
        labels: Predicted instance labels with the same shape.
        gold_slices: Annotations from ``find_gold_slices``.

    Returns:
        The figure, or ``None`` when there are no annotations.
    """
    if not gold_slices:
        print("No gold-segmentation annotations are available.")
        return None
    figure, axes = plt.subplots(
        len(gold_slices), 3, figsize=(14, 4 * len(gold_slices)), squeeze=False
    )
    for row, gold in zip(axes, gold_slices):
        gold_labels = tifffile.imread(gold.path)
        predicted = gold.take(labels)
        for axis in row:
            axis.imshow(gold.take(images), cmap="gray")
        row[1].imshow(_masked(gold_labels, gold_labels != 0), cmap="tab20", alpha=0.6)
        row[2].imshow(_masked(predicted, predicted != 0), cmap="tab20", alpha=0.6)
        row[0].set_title(f"{gold.label}: raw image")
        row[1].set_title("Sparse gold instances")
        row[2].set_title("Predicted instances")
    _clear_ticks(axes)
    figure.tight_layout()
    return figure


def plot_label_inputs(
    images: np.ndarray,
    labels: np.ndarray,
    foreground: np.ndarray,
    contours: np.ndarray,
    frame_numbers: list[int],
    display_frames: list[int] | None = None,
) -> Figure:
    """Show raw image, labels and the Ultrack inputs derived from the labels.

    Args:
        images: Raw 2D stack.
        labels: Instance labels with the same shape.
        foreground: Boolean foreground made from ``labels``.
        contours: Contour map made from ``labels``.
        frame_numbers: Frame number of each entry along the first axis.
        display_frames: Frame numbers to show; ``None`` shows every frame.

    Returns:
        The figure.
    """
    indices = _select(frame_numbers, display_frames)
    figure, axes = plt.subplots(
        len(indices), 4, figsize=(18, 4 * len(indices)), squeeze=False
    )
    titles = ["Raw image", "Instance labels", "Ultrack foreground", "Ultrack contours"]
    for row, index in zip(axes, indices):
        row[0].imshow(images[index], cmap="gray")
        row[1].imshow(labels[index], cmap="nipy_spectral")
        row[2].imshow(foreground[index], cmap="gray")
        row[3].imshow(contours[index], cmap="magma")
        for axis, title in zip(row, titles):
            axis.set_title(title)
        row[0].set_ylabel(f"Frame {frame_numbers[index]}")
    _clear_ticks(axes)
    figure.tight_layout()
    return figure


def plot_result_labels(raw: np.ndarray, labels: np.ndarray, title: str) -> Figure:
    """Show a raw frame, the tracking result labels, and the labels over raw.

    Args:
        raw: One raw frame, 2D or 3D (the middle z-slice is shown).
        labels: Result labels for the same frame and shape.
        title: Figure title.

    Returns:
        The figure.

    Raises:
        ValueError: If ``raw`` and ``labels`` have different shapes.
    """
    labels = np.asarray(labels)
    if raw.shape != labels.shape:
        raise ValueError(f"Shapes differ: raw={raw.shape}, labels={labels.shape}.")
    image, label_plane = middle_plane(raw), middle_plane(labels)
    masked = _masked(label_plane, label_plane != 0)
    figure, axes = plt.subplots(1, 3, figsize=(14, 5))
    axes[0].imshow(image, cmap="gray")
    axes[1].imshow(masked, cmap="nipy_spectral")
    axes[2].imshow(image, cmap="gray")
    axes[2].imshow(masked, cmap="nipy_spectral", alpha=0.5)
    for axis, axis_title in zip(
        axes, ["Raw image", "Ultrack result labels", "Ultrack labels over raw"]
    ):
        axis.set_title(axis_title)
        axis.axis("off")
    figure.suptitle(title, fontsize=14)
    figure.tight_layout()
    return figure


def save_figure(figure: Figure | None, path: Path) -> None:
    """Save a figure as a 150-dpi PNG, creating the folder if needed.

    Args:
        figure: Figure to save; ``None`` (no annotations) is skipped.
        path: Output file path.
    """
    if figure is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, bbox_inches="tight")
    print(f"Saved figure: {path}")
