"""Compare a foreground map with sparse CTC gold segmentation.

Gold segmentation covers only selected cells, so these helpers measure how much
of each annotated cell the foreground captures. Unlabelled pixels are not
treated as true background. Gold files are found for 2D frames
(``man_seg012.tif``) and for single z-slices of 3D volumes
(``man_seg_000_013.tif``).
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import tifffile
from scipy import ndimage as ndi


@dataclass(frozen=True)
class GoldSlice:
    """One 2D gold-segmentation annotation and where it sits in the raw stack.

    Attributes:
        index: Position of the frame along the first axis of the raw stack.
        frame: CTC frame number.
        z: Annotated z-slice for 3D data, or ``None`` for 2D data.
        path: Path to the gold-segmentation TIFF.
    """

    index: int
    frame: int
    z: int | None
    path: Path

    @property
    def label(self) -> str:
        """Short text naming the frame and, for 3D data, the z-slice."""
        if self.z is None:
            return f"Frame {self.frame:03d}"
        return f"Frame {self.frame:03d}, z={self.z}"

    def take(self, stack: np.ndarray) -> np.ndarray:
        """Return the 2D plane of ``stack`` that this annotation covers."""
        if self.z is None:
            return stack[self.index]
        return stack[self.index, self.z]


def find_gold_slices(
    gt_seg_dir: Path,
    frame_numbers: list[int],
    is_3d: bool = False,
    only_frames: list[int] | None = None,
) -> list[GoldSlice]:
    """Find the gold-segmentation files for the loaded frames.

    Args:
        gt_seg_dir: The ``<sequence>_GT/SEG`` folder.
        frame_numbers: Frame numbers of the loaded raw stack, in order.
        is_3d: Whether annotations are z-slices of 3D volumes.
        only_frames: Frame numbers to look for; ``None`` checks every frame.

    Returns:
        One entry per annotation file, in frame order. Frames without a gold
        file are reported and skipped.
    """
    gold_slices = []
    for index, frame in enumerate(frame_numbers):
        if only_frames is not None and frame not in only_frames:
            continue
        if is_3d:
            paths = sorted(gt_seg_dir.glob(f"man_seg_{frame:03d}_*.tif"))
        else:
            paths = [gt_seg_dir / f"man_seg{frame:03d}.tif"]
            paths = [path for path in paths if path.is_file()]
        if not paths:
            print(f"No gold-segmentation file for frame {frame:03d}.")
        for path in paths:
            z = int(path.stem.rsplit("_", 1)[1]) if is_3d else None
            gold_slices.append(GoldSlice(index, frame, z, path))
    return gold_slices


def gold_object_overlap(
    gold_labels: np.ndarray,
    detected_mask: np.ndarray,
    min_coverage: float,
) -> list[dict]:
    """Match each gold object to the detected component that overlaps it most.

    Args:
        gold_labels: 2D gold instance labels; 0 is unlabelled.
        detected_mask: 2D boolean foreground on the same plane.
        min_coverage: Fraction of a gold object that must be covered for it to
            count as matched.

    Returns:
        One record per gold object with its area, best component, coverage
        and IoU.

    Raises:
        ValueError: If the two arrays have different shapes.
    """
    if gold_labels.shape != detected_mask.shape:
        raise ValueError(
            f"Shape mismatch: gold={gold_labels.shape}, detected={detected_mask.shape}."
        )
    detected_labels, _ = ndi.label(detected_mask)
    records = []
    for gold_id in np.unique(gold_labels[gold_labels != 0]):
        gold_object = gold_labels == gold_id
        gold_area = int(gold_object.sum())
        component_ids, counts = np.unique(
            detected_labels[gold_object], return_counts=True
        )
        counts = counts[component_ids != 0]
        component_ids = component_ids[component_ids != 0]

        best_component, intersection, detected_area, iou = 0, 0, 0, 0.0
        if len(component_ids):
            best = int(np.argmax(counts))
            best_component = int(component_ids[best])
            intersection = int(counts[best])
            detected_area = int((detected_labels == best_component).sum())
            iou = intersection / (gold_area + detected_area - intersection)

        coverage = intersection / gold_area
        records.append(
            {
                "gold label": int(gold_id),
                "gold area": gold_area,
                "detected component": best_component,
                "detected area": detected_area,
                "gold coverage": coverage,
                "IoU": iou,
                "matched": coverage >= min_coverage,
            }
        )
    return records


def compare_foreground_to_gold(
    foreground: np.ndarray,
    gold_slices: list[GoldSlice],
    min_coverage: float = 0.5,
) -> pd.DataFrame:
    """Measure gold-object coverage and IoU on every annotated plane.

    Args:
        foreground: Boolean foreground stack, 2D or 3D per frame.
        gold_slices: Annotations from :func:`find_gold_slices`.
        min_coverage: Coverage needed for a gold object to count as matched.

    Returns:
        One row per gold object, with its frame and (for 3D data) z-slice.
    """
    rows = []
    for gold in gold_slices:
        gold_labels = tifffile.imread(gold.path)
        detected = gold.take(foreground).astype(bool)
        for record in gold_object_overlap(gold_labels, detected, min_coverage):
            rows.append({"frame": gold.frame, "z slice": gold.z, **record})
    results = pd.DataFrame(rows)
    if not results.empty and results["z slice"].isna().all():
        results = results.drop(columns="z slice")
    return results.round(3)


def summarize_gold_overlap(object_results: pd.DataFrame) -> pd.DataFrame:
    """Summarize per-object results for each annotated frame or z-slice.

    Args:
        object_results: Output of :func:`compare_foreground_to_gold`.

    Returns:
        Counts of annotated and matched objects with mean and median coverage
        and median IoU, rounded to three decimal places.
    """
    if object_results.empty:
        print("No annotated gold objects were found.")
        return object_results
    keys = [key for key in ("frame", "z slice") if key in object_results]
    summary = object_results.groupby(keys, as_index=False).agg(
        annotated_objects=("gold label", "count"),
        matched_objects=("matched", "sum"),
        mean_gold_coverage=("gold coverage", "mean"),
        median_gold_coverage=("gold coverage", "median"),
        median_iou=("IoU", "median"),
    )
    return summary.round(3)
