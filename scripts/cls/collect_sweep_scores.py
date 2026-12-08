"""Collect the scores of an Ultrack sweep into one table.

Reads <sweep_dir>/<setting>_<value>/scores.csv (written by jobs/ultrack_one_at_a_time_sweep.sh),
adds the setting and value as columns, and saves <sweep_dir>/sweep_scores.csv.
If a baseline scores.csv is given, it adds each run's change from the baseline.

Example:
  python scripts/cls/collect_sweep_scores.py \
      runs/ultrack/Fluo-N2DH-GOWT1/sweep/01 \
      --baseline runs/ultrack/Fluo-N2DH-GOWT1/baseline/01/scores.csv
"""

import argparse
from pathlib import Path

import pandas as pd

MAIN_METRICS = ["DET", "SEG", "TRA", "LNK", "CTB"]


def parse_args():
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("sweep_dir", type=Path, help="folder with one subfolder per run")
    p.add_argument("--baseline", type=Path, help="scores.csv of the baseline run")
    return p.parse_args()


def read_scores(path):
    """Read one scores.csv and add CTB = (SEG + TRA) / 2."""
    # ctc_evaluate separates values with ";" (sep=None detects the separator)
    scores = pd.read_csv(path, sep=None, engine="python")
    if "SEG" in scores.columns and "TRA" in scores.columns:
        scores["CTB"] = (scores["SEG"] + scores["TRA"]) / 2
    return scores


def main():
    """Build the table, save it and print the main metrics."""
    a = parse_args()
    runs = []
    for path in sorted(a.sweep_dir.glob("*/scores.csv")):
        scores = read_scores(path)
        # Folder names look like "max_distance_25" or "disappear_weight_-0.01"
        setting, value = path.parent.name.rsplit("_", 1)
        scores.insert(0, "value", float(value))
        scores.insert(0, "setting", setting)
        runs.append(scores)
    if not runs:
        raise SystemExit(f"no */scores.csv found in {a.sweep_dir}")

    table = pd.concat(runs, ignore_index=True).sort_values(["setting", "value"])
    shown = ["setting", "value"] + [m for m in MAIN_METRICS if m in table.columns]

    if a.baseline:
        baseline = read_scores(a.baseline).iloc[0]
        for metric in MAIN_METRICS:
            if metric in table.columns and metric in baseline.index:
                table[f"{metric}_change"] = table[metric] - baseline[metric]
        if "CTB_change" in table.columns:
            shown.append("CTB_change")

    table.to_csv(a.sweep_dir / "sweep_scores.csv", index=False)
    print(table[shown].round(3).to_string(index=False))
    print(f"\nSaved {a.sweep_dir / 'sweep_scores.csv'}")


if __name__ == "__main__":
    main()
