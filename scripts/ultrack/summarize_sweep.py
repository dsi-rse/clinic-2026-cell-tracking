"""Combine the scores of every run in a parameter sweep into one table.

Reads ``sweep_runs.json`` written by ``sweep_max_distance.py`` and the
``ctc_metrics.csv`` that ``evaluate_ctc_result.py`` wrote for each run, then
saves one CSV with a row per run.

Run from the repository root:

    python scripts/ultrack/summarize_sweep.py \
        --sweep-dir <RUN_ROOT>/gardel-loose-colony/max-distance-sweep \
        --output-csv output/gardel_max_distance_sweep.csv
"""

import argparse
import json
from pathlib import Path

import pandas as pd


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
        "--sweep-dir",
        type=Path,
        required=True,
        help="Folder written by sweep_max_distance.py.",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        required=True,
        help="Where to save the combined table.",
    )
    return parser.parse_args()


def load_run_scores(run: dict) -> pd.DataFrame:
    """Load one run's metrics and add its settings as columns.

    Args:
        run: One entry of ``sweep_runs.json``, with ``result_dir`` and the
            run's settings.

    Returns:
        The run's metrics table with the run's settings added as columns.

    Raises:
        FileNotFoundError: If the run has not been scored yet.
    """
    result_dir = Path(run["result_dir"])
    metrics_path = (
        result_dir.parent / "evaluation" / result_dir.name / "ctc_metrics.csv"
    )
    if not metrics_path.is_file():
        raise FileNotFoundError(
            f"No scores for {result_dir}. Run evaluate_ctc_result.py on it first "
            f"(expected {metrics_path})."
        )

    scores = pd.read_csv(metrics_path)
    for setting in [
        "max_distance",
        "min_area",
        "max_area",
        "min_frontier",
        "track_count",
    ]:
        scores.insert(0, setting, run[setting])
    return scores


def main() -> None:
    """Combine all runs' scores and save them to one CSV."""
    args = parse_args()
    runs_path = args.sweep_dir / "sweep_runs.json"
    if not runs_path.is_file():
        raise FileNotFoundError(f"Sweep summary does not exist: {runs_path}")

    runs = json.loads(runs_path.read_text())
    table = pd.concat([load_run_scores(run) for run in runs], ignore_index=True)

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.output_csv, index=False)
    print(table.to_string(index=False))
    print(f"Saved {args.output_csv}")


if __name__ == "__main__":
    main()
