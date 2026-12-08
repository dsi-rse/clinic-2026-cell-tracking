"""Open napari to hand-correct tracking labels into a ground truth.

Loads the raw crop and the label stack being corrected, then adds helper
commands to napari's console (the >_ button). Type ``helpers()`` there for the
list. Needs a display, so run it on a laptop, not on the cluster.

Start from a copy of the Ultrack labels the first time, then keep working on
the same file:

    cp <RUN_ROOT>/gardel-loose-colony/pred_tracked_labels.tif \
       <RUN_ROOT>/gardel-loose-colony/gt_labels.tif

    PYTHONPATH=src python scripts/annotation/annotate_ground_truth.py \
        --image <RUN_ROOT>/gardel-loose-colony/crop_raw.tif \
        --labels <RUN_ROOT>/gardel-loose-colony/gt_labels.tif \
        --divisions <RUN_ROOT>/gardel-loose-colony/divisions.csv \
        --error-log <RUN_ROOT>/gardel-loose-colony/error_log.csv
"""

import argparse
from pathlib import Path

import numpy as np
import tifffile

from cell_tracking.annotation import (
    append_to_error_log,
    build_track_table,
    find_track_gaps,
    find_unexplained_tracks,
    load_divisions,
    replace_label,
    save_divisions,
    suggest_track_joins,
    swap_labels,
)

HELP_TEXT = """Annotation helpers:
  check()                     list gaps, suggested joins and unexplained tracks
  go(track_id, frame)         jump to a nucleus, ready to draw it with that label
  rename(old, new, start=0)   relabel old as new from frame `start` on (new=0 deletes)
  swap(a, b, start)           swap two labels from frame `start` on
  divide(parent, *daughters)  record a division
  split_division(parent, daughter, frame)
                              the parent's label continued into one daughter:
                              give that daughter a new label from `frame` on
  log(type, ids, frame, note="")  add a correction to the error log
  save()                      save the labels and divisions
  draw_tracks()               redraw the track lines from the current labels"""


def parse_args() -> argparse.Namespace:
    """Read the command-line arguments.

    Returns:
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--image", type=Path, required=True, help="Raw image stack (T, Y, X)."
    )
    parser.add_argument(
        "--labels",
        type=Path,
        required=True,
        help="Label stack being corrected. save() overwrites this file.",
    )
    parser.add_argument(
        "--divisions",
        type=Path,
        required=True,
        help="CSV of recorded divisions. Created on the first save().",
    )
    parser.add_argument(
        "--error-log",
        type=Path,
        required=True,
        help="CSV of logged corrections. Created on the first log().",
    )
    parser.add_argument(
        "--edge-margin",
        type=int,
        default=60,
        help="Pixels from the crop edge where tracks may start or end unexplained.",
    )
    return parser.parse_args()


def make_console_helpers(viewer, labels_layer, args: argparse.Namespace) -> dict:
    """Build the helper commands that are added to napari's console.

    Args:
        viewer: The open ``napari.Viewer``.
        labels_layer: The labels layer being corrected.
        args: Parsed command-line arguments, for the file paths.

    Returns:
        A dict mapping each command name to its function.
    """
    parents = load_divisions(args.divisions)
    n_frames = labels_layer.data.shape[0]
    image_shape = labels_layer.data.shape[1:]

    def check() -> None:
        """Print gaps, suggested joins and unexplained tracks."""
        table = build_track_table(labels_layer.data)
        print(
            f"{table.id.nunique()} tracks, {len(parents)} division daughters recorded"
        )
        print("\nGAPS:")
        for track_id, missing in find_track_gaps(table).items():
            print(f"  ID {track_id}: missing frames {missing}")
        print("\nSUGGESTED JOINS:")
        for join in suggest_track_joins(table, n_frames, parents):
            line = (
                f"  ID {join['ended_id']} ends {join['end_frame']} -> ID "
                f"{join['started_id']} starts {join['start_frame']}, "
                f"{join['distance']:.0f}px: "
                f"rename({join['started_id']}, {join['ended_id']})"
            )
            if join["second_candidate"] is not None:
                line += f"  POSSIBLE DIVISION (also ID {join['second_candidate']})"
            print(line)
        print("\nUNEXPLAINED:")
        unexplained = find_unexplained_tracks(
            table, image_shape, n_frames, parents, args.edge_margin
        )
        for track in unexplained:
            print(
                f"  ID {track['id']} (frames {track['first_frame']}-"
                f"{track['last_frame']}): {track['reason']}"
            )
        print(f"\n{len(unexplained)} unexplained tracks left.")

    def go(track_id: int, frame: int) -> None:
        """Jump to a track in a frame and select its label with the polygon tool."""
        table = build_track_table(labels_layer.data)
        rows = table[table.id == track_id]
        if rows.empty:
            raise ValueError(f"Track {track_id} does not exist.")
        nearest = rows.iloc[int((rows.t - frame).abs().to_numpy().argmin())]
        viewer.dims.set_point(0, frame)
        viewer.scene.camera.center = (float(nearest.y), float(nearest.x))
        viewer.scene.camera.zoom = 3
        viewer.layers.selection.active = labels_layer
        labels_layer.selected_label = int(track_id)
        labels_layer.mode = "polygon"

    def rename(old_id: int, new_id: int, start: int = 0) -> None:
        """Relabel ``old_id`` as ``new_id`` from frame ``start`` on."""
        replace_label(labels_layer.data, old_id, new_id, start)
        labels_layer.refresh()

    def swap(first_id: int, second_id: int, start: int) -> None:
        """Swap two labels from frame ``start`` on."""
        swap_labels(labels_layer.data, first_id, second_id, start)
        labels_layer.refresh()

    def divide(parent_id: int, *daughter_ids: int) -> None:
        """Record that ``parent_id`` divided into ``daughter_ids``."""
        for daughter_id in daughter_ids:
            parents[int(daughter_id)] = int(parent_id)
        print(f"Division recorded: {parent_id} -> {list(daughter_ids)}")

    def split_division(parent_id: int, daughter_id: int, frame: int) -> None:
        """Give the daughter that kept the parent's label a new label."""
        new_id = int(labels_layer.data.max()) + 1
        rename(parent_id, new_id, frame)
        divide(parent_id, new_id, daughter_id)
        print(f"The daughter that kept label {parent_id} is now {new_id}")

    def log(error_type: str, ids: str, frame, note: str = "") -> None:
        """Add one correction to the error log."""
        append_to_error_log(args.error_log, error_type, str(ids), str(frame), note)
        print(f"Logged: {error_type} {ids} at frame {frame}")

    def save() -> None:
        """Save the corrected labels and the recorded divisions."""
        tifffile.imwrite(args.labels, labels_layer.data.astype(np.uint16))
        save_divisions(parents, args.divisions)
        print(f"Saved {args.labels} and {args.divisions}")

    def draw_tracks() -> None:
        """Redraw the track lines from the current labels."""
        table = build_track_table(labels_layer.data)
        if "tracks" in viewer.layers:
            viewer.layers.remove("tracks")
        viewer.add_tracks(
            table[["id", "t", "y", "x"]].values, name="tracks", tail_length=20
        )
        viewer.layers.selection.active = labels_layer

    def helpers() -> None:
        """Print the list of helper commands."""
        print(HELP_TEXT)

    return {
        "check": check,
        "go": go,
        "rename": rename,
        "swap": swap,
        "divide": divide,
        "split_division": split_division,
        "log": log,
        "save": save,
        "draw_tracks": draw_tracks,
        "helpers": helpers,
    }


def main() -> None:
    """Open napari with the image, the labels and the helper commands."""
    args = parse_args()
    for path in [args.image, args.labels]:
        if not path.is_file():
            raise FileNotFoundError(f"File does not exist: {path}")

    import napari

    viewer = napari.Viewer(title="Ground-truth annotation")
    viewer.add_image(tifffile.imread(args.image), name="image")
    labels_layer = viewer.add_labels(tifffile.imread(args.labels), name="labels")

    helpers = make_console_helpers(viewer, labels_layer, args)
    viewer.update_console(helpers)
    helpers["draw_tracks"]()
    print(HELP_TEXT)
    napari.run()


if __name__ == "__main__":
    main()
