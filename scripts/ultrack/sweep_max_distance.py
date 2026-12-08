"""Track the same instance labels with Ultrack at several max_distance values.

For each value, this runs Ultrack on the labels and exports a Cell Tracking
Challenge result to ``<output-dir>/max_distance_<value>/01_RES``. Score each
result afterwards with ``evaluate_ctc_result.py`` in the evaluation
environment, and combine the scores with ``summarize_sweep.py``.

Run from the repository root:

    PYTHONPATH=src python scripts/ultrack/sweep_max_distance.py \
        --labels <RUN_ROOT>/gardel-loose-colony/pred_seg.tif \
        --output-dir <RUN_ROOT>/gardel-loose-colony/max-distance-sweep \
        --max-distance 40 60 80
"""

import argparse
import json
from pathlib import Path

import tifffile

from cell_tracking.ultrack_sweep import track_labels_with_ultrack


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
        help="Instance-label TIFF stack shaped (T, Y, X), e.g. Cellpose masks.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Folder that receives one subfolder per max_distance value.",
    )
    parser.add_argument(
        "--max-distance",
        type=float,
        nargs="+",
        default=[40, 60, 80],
        help="max_distance values to test, in pixels.",
    )
    parser.add_argument("--min-area", type=int, default=500)
    parser.add_argument("--max-area", type=int, default=8000)
    parser.add_argument("--min-frontier", type=float, default=0.5)
    parser.add_argument("--num-workers", type=int, default=1)
    return parser.parse_args()


def run_one_setting(args: argparse.Namespace, labels, max_distance: float) -> dict:
    """Track the labels at one max_distance value and export a CTC result.

    Args:
        args: Parsed command-line arguments.
        labels: Instance-label stack shaped (T, Y, X).
        max_distance: The max_distance value for this run, in pixels.

    Returns:
        A summary of this run: its settings, result folder and track count.
    """
    run_dir = args.output_dir / f"max_distance_{max_distance:g}"
    result_dir = run_dir / "01_RES"
    print(f"Tracking with max_distance={max_distance:g} into {run_dir}")

    tracker = track_labels_with_ultrack(
        labels,
        working_dir=run_dir / "ultrack_db",
        max_distance=max_distance,
        min_area=args.min_area,
        max_area=args.max_area,
        min_frontier=args.min_frontier,
        n_workers=args.num_workers,
    )
    tracks, _ = tracker.to_tracks_layer()
    tracker.to_ctc(result_dir, overwrite=True)

    return {
        "max_distance": max_distance,
        "min_area": args.min_area,
        "max_area": args.max_area,
        "min_frontier": args.min_frontier,
        "track_count": int(tracks["track_id"].nunique()),
        "result_dir": str(result_dir),
    }


def main() -> None:
    """Run the sweep and save a JSON summary of every run."""
    args = parse_args()
    if not args.labels.is_file():
        raise FileNotFoundError(f"Labels file does not exist: {args.labels}")

    labels = tifffile.imread(args.labels)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    runs = [run_one_setting(args, labels, value) for value in args.max_distance]

    summary_path = args.output_dir / "sweep_runs.json"
    summary_path.write_text(json.dumps(runs, indent=2))
    print(f"Saved {summary_path}")


if __name__ == "__main__":
    main()
