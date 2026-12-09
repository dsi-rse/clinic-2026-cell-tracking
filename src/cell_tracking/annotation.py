"""Helpers for hand-correcting tracking labels and exporting them as ground truth.

The functions here work on plain arrays and tables, so they can be used both
from the napari annotation session and from scripts without a display.
"""

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import tifffile

DIVISION_COLUMNS = ["daughter_id", "parent_id"]
ERROR_LOG_COLUMNS = ["type", "ids", "frame", "note"]


def build_track_table(labels: np.ndarray) -> pd.DataFrame:
    """List every label in every frame with its centroid.

    Args:
        labels: Label stack shaped (T, Y, X). Each nonzero value is one track ID.

    Returns:
        A table with one row per label per frame and columns ``id``, ``t``,
        ``y`` and ``x``, sorted by ``id`` then ``t``.
    """
    from skimage.measure import regionprops

    rows = [
        [region.label, frame_index, *region.centroid]
        for frame_index, frame in enumerate(labels)
        for region in regionprops(frame)
    ]
    table = pd.DataFrame(rows, columns=["id", "t", "y", "x"])
    table[["id", "t"]] = table[["id", "t"]].astype(int)
    return table.sort_values(["id", "t"]).reset_index(drop=True)


def find_track_gaps(table: pd.DataFrame) -> dict[int, list[int]]:
    """Find tracks that are missing in some frames between their first and last.

    Args:
        table: Output of ``build_track_table``.

    Returns:
        A dict mapping each track ID with gaps to its missing frame numbers.
    """
    gaps = {}
    for track_id, frames in table.groupby("id")["t"]:
        missing = sorted(set(range(frames.min(), frames.max() + 1)) - set(frames))
        if missing:
            gaps[int(track_id)] = missing
    return gaps


def suggest_track_joins(
    table: pd.DataFrame,
    n_frames: int,
    parents: dict[int, int],
    max_distance: float = 80,
    max_frame_gap: int = 2,
) -> list[dict]:
    """Suggest tracks that may be one nucleus split across two IDs.

    For every track that ends before the last frame, looks for a track that
    starts within ``max_frame_gap`` frames, close to where the first one ended.
    Recorded division daughters and parents are skipped.

    Args:
        table: Output of ``build_track_table``.
        n_frames: Number of frames in the movie.
        parents: Recorded divisions, mapping daughter ID to parent ID.
        max_distance: Largest jump in pixels to suggest.
        max_frame_gap: Largest number of frames between the end and the start.

    Returns:
        One dict per suggestion with ``ended_id``, ``end_frame``, ``started_id``,
        ``start_frame``, ``distance`` and ``second_candidate``. A second
        candidate within ``max_distance`` hints at a division.
    """
    firsts = table.groupby("id").first()
    lasts = table.groupby("id").last()
    daughters = set(parents)
    parent_ids = set(parents.values())

    suggestions = []
    for ended_id, end in lasts[lasts.t < n_frames - 1].iterrows():
        if ended_id in parent_ids:
            continue
        starts = firsts[
            (firsts.t > end.t)
            & (firsts.t <= end.t + max_frame_gap)
            & ~firsts.index.isin(daughters)
        ]
        if starts.empty:
            continue
        distances = np.hypot(starts.y - end.y, starts.x - end.x).sort_values()
        if distances.iloc[0] >= max_distance:
            continue
        has_second = len(distances) > 1 and distances.iloc[1] < max_distance
        suggestions.append(
            {
                "ended_id": int(ended_id),
                "end_frame": int(end.t),
                "started_id": int(distances.index[0]),
                "start_frame": int(firsts.loc[distances.index[0], "t"]),
                "distance": float(distances.iloc[0]),
                "second_candidate": int(distances.index[1]) if has_second else None,
            }
        )
    return suggestions


def is_near_crop_edge(
    row: pd.Series, image_shape: tuple[int, int], edge_margin: int
) -> bool:
    """Check whether a track position lies within ``edge_margin`` of the crop edge.

    Args:
        row: One row of ``build_track_table`` with ``y`` and ``x`` columns.
        image_shape: (height, width) of one frame.
        edge_margin: Distance in pixels from the edge that counts as the edge.

    Returns:
        True if the position is within ``edge_margin`` pixels of any edge.
    """
    height, width = image_shape
    return (
        row.y < edge_margin
        or row.x < edge_margin
        or row.y > height - edge_margin
        or row.x > width - edge_margin
    )


def find_unexplained_tracks(
    table: pd.DataFrame,
    image_shape: tuple[int, int],
    n_frames: int,
    parents: dict[int, int],
    edge_margin: int = 60,
) -> list[dict]:
    """Find tracks that start or end inside the crop without a recorded reason.

    A track that starts after the first frame or ends before the last frame is
    explained if it is a recorded division daughter (start), a recorded parent
    (end), or within ``edge_margin`` pixels of the crop edge.

    Args:
        table: Output of ``build_track_table``.
        image_shape: (height, width) of one frame.
        n_frames: Number of frames in the movie.
        parents: Recorded divisions, mapping daughter ID to parent ID.
        edge_margin: Distance in pixels from the edge that counts as the edge.

    Returns:
        One dict per unexplained track with ``id``, ``first_frame``,
        ``last_frame`` and ``reason``.
    """
    firsts = table.groupby("id").first()
    lasts = table.groupby("id").last()

    unexplained = []
    for track_id in firsts.index:
        first, last = firsts.loc[track_id], lasts.loc[track_id]
        first_at_edge = is_near_crop_edge(first, image_shape, edge_margin)
        last_at_edge = is_near_crop_edge(last, image_shape, edge_margin)
        reasons = []
        if first.t > 0 and track_id not in parents and not first_at_edge:
            reasons.append(f"starts inside at frame {int(first.t)}")
        ends_early = last.t < n_frames - 1
        if ends_early and track_id not in parents.values() and not last_at_edge:
            reasons.append(f"ends inside at frame {int(last.t)}")
        if reasons:
            unexplained.append(
                {
                    "id": int(track_id),
                    "first_frame": int(first.t),
                    "last_frame": int(last.t),
                    "reason": ", ".join(reasons),
                }
            )
    return unexplained


def replace_label(
    labels: np.ndarray, old_id: int, new_id: int, start_frame: int = 0
) -> None:
    """Give every pixel labeled ``old_id`` the label ``new_id``, in place.

    Args:
        labels: Label stack shaped (T, Y, X). Changed in place.
        old_id: Label to replace. Use ``new_id=0`` to delete it.
        new_id: Label to write in its place.
        start_frame: First frame to change; earlier frames are left alone.
    """
    later_frames = labels[start_frame:]
    later_frames[later_frames == old_id] = new_id


def swap_labels(
    labels: np.ndarray, first_id: int, second_id: int, start_frame: int
) -> None:
    """Swap two labels from ``start_frame`` onward, in place.

    Args:
        labels: Label stack shaped (T, Y, X). Changed in place.
        first_id: One of the two labels to swap.
        second_id: The other label.
        start_frame: First frame where the two labels are swapped.
    """
    later_frames = labels[start_frame:]
    is_first = later_frames == first_id
    is_second = later_frames == second_id
    later_frames[is_first] = second_id
    later_frames[is_second] = first_id


def load_divisions(path: Path) -> dict[int, int]:
    """Read recorded divisions from a CSV file.

    Args:
        path: CSV with columns ``daughter_id`` and ``parent_id``. A missing file
            means no divisions have been recorded yet.

    Returns:
        A dict mapping daughter ID to parent ID.
    """
    if not path.is_file():
        return {}
    table = pd.read_csv(path)
    return dict(
        zip(table.daughter_id.astype(int), table.parent_id.astype(int), strict=True)
    )


def save_divisions(parents: dict[int, int], path: Path) -> None:
    """Write recorded divisions to a CSV file.

    Args:
        parents: Dict mapping daughter ID to parent ID.
        path: Output CSV with columns ``daughter_id`` and ``parent_id``.
    """
    table = pd.DataFrame(sorted(parents.items()), columns=DIVISION_COLUMNS)
    table.to_csv(path, index=False)


def append_to_error_log(
    path: Path, error_type: str, ids: str, frame: str, note: str = ""
) -> None:
    """Add one correction to the error log CSV, creating it if needed.

    Args:
        path: Error log CSV with columns ``type``, ``ids``, ``frame``, ``note``.
        error_type: Kind of error, such as ``"broken track"`` or
            ``"missed division"``. Use the same names throughout.
        ids: Track IDs involved, such as ``"6 -> 7"``.
        frame: Frame where the error was found.
        note: Optional free-text detail.
    """
    is_new = not path.is_file()
    with path.open("a", newline="") as log_file:
        writer = csv.writer(log_file)
        if is_new:
            writer.writerow(ERROR_LOG_COLUMNS)
        writer.writerow([error_type, ids, frame, note])


def compute_track_spans(labels: np.ndarray) -> dict[int, tuple[int, int, int]]:
    """Find the first frame, last frame and frame count of every track.

    Args:
        labels: Label stack shaped (T, Y, X).

    Returns:
        A dict mapping each track ID to (first_frame, last_frame, n_frames).
    """
    spans: dict[int, tuple[int, int, int]] = {}
    for frame_index, frame in enumerate(labels):
        for track_id in np.unique(frame)[1:]:
            track_id = int(track_id)
            first, last, count = spans.get(track_id, (frame_index, frame_index, 0))
            spans[track_id] = (
                min(first, frame_index),
                max(last, frame_index),
                count + 1,
            )
    return spans


def write_ground_truth(
    labels: np.ndarray, parents: dict[int, int], ground_truth_dir: Path
) -> int:
    """Write corrected labels as a Cell Tracking Challenge ground-truth folder.

    Writes ``TRA/man_trackNNN.tif`` and ``SEG/man_segNNN.tif`` for every frame,
    and ``TRA/man_track.txt`` with one line per track:
    ``track_id first_frame last_frame parent_id`` (0 means no parent).

    Args:
        labels: Corrected label stack shaped (T, Y, X), one ID per track.
        parents: Recorded divisions, mapping daughter ID to parent ID.
        ground_truth_dir: Output folder, such as ``.../01_GT``.

    Returns:
        The number of tracks written.

    Raises:
        ValueError: If a track is missing in some frames between its first and
            last frame, which the CTC format does not allow.
    """
    spans = compute_track_spans(labels)
    gapped = sorted(
        track_id
        for track_id, (first, last, count) in spans.items()
        if count != last - first + 1
    )
    if gapped:
        raise ValueError(
            f"Tracks with gaps cannot be written in CTC format: {gapped}. "
            "Split each at its gap and record the later part as a daughter."
        )

    tracking_dir = ground_truth_dir / "TRA"
    segmentation_dir = ground_truth_dir / "SEG"
    tracking_dir.mkdir(parents=True, exist_ok=True)
    segmentation_dir.mkdir(parents=True, exist_ok=True)

    for frame_index, frame in enumerate(labels):
        frame = frame.astype(np.uint16)
        tifffile.imwrite(tracking_dir / f"man_track{frame_index:03d}.tif", frame)
        tifffile.imwrite(segmentation_dir / f"man_seg{frame_index:03d}.tif", frame)

    with (tracking_dir / "man_track.txt").open("w") as track_file:
        for track_id, (first, last, _) in sorted(spans.items()):
            parent = parents.get(track_id, 0)
            parent = parent if parent in spans else 0
            track_file.write(f"{track_id} {first} {last} {parent}\n")
    return len(spans)
