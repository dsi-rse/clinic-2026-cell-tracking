"""Export hand-corrected labels as a Cell Tracking Challenge ground truth.

Reads the corrected label stack and the recorded divisions saved by
``annotate_ground_truth.py`` and writes ``TRA`` and ``SEG`` folders that
``scripts/ultrack/evaluate_ctc_result.py`` can score results against. No
display is needed, so this runs on the cluster too.

Run from the repository root:

    PYTHONPATH=src python scripts/annotation/export_ground_truth.py \
        --labels <RUN_ROOT>/gardel-loose-colony/gt_labels.tif \
        --divisions <RUN_ROOT>/gardel-loose-colony/divisions.csv \
        --output-dir <RUN_ROOT>/gardel-loose-colony/ctc/01_GT
"""

import argparse
from pathlib import Path

import tifffile

from cell_tracking.annotation import load_divisions, write_ground_truth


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
        "--labels",
        type=Path,
        required=True,
        help="Corrected label stack (T, Y, X).",
    )
    parser.add_argument(
        "--divisions",
        type=Path,
        required=True,
        help="CSV of recorded divisions (daughter_id, parent_id).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Ground-truth folder to write, such as .../01_GT.",
    )
    return parser.parse_args()


def main() -> None:
    """Export the corrected labels and divisions in CTC format."""
    args = parse_args()
    if not args.labels.is_file():
        raise FileNotFoundError(f"Labels file does not exist: {args.labels}")

    labels = tifffile.imread(args.labels)
    parents = load_divisions(args.divisions)
    track_count = write_ground_truth(labels, parents, args.output_dir)
    print(f"Wrote {track_count} tracks ({len(parents)} with a parent)")
    print(f"Saved to {args.output_dir}")


if __name__ == "__main__":
    main()
