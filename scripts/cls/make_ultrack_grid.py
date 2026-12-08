"""Write every combination of Ultrack settings, for jobs/ultrack_grid.sh.

Give each setting with --param, followed by its values. Put the current
(reference) value FIRST in every list: configuration c000 is then the reference.

Writes two files in grid_dir:
  configs.csv  one row per configuration (for reading and for compare_grid_scores.py)
  configs.txt  one line per configuration: "<config_id> <options>" (for the job)

Example:
  python scripts/cls/make_ultrack_grid.py runs/ultrack/CLS-grid/cyto3 \
      --param max_distance 35 25 50 --param power 4 2 1 \
      --param min_area 50 20 100 --param disappear_weight -0.001 -0.01 -0.1
"""

import argparse
import itertools
from pathlib import Path

import pandas as pd

# Settings that scripts/cls/ultrack_from_labels.py accepts
SETTINGS = [
    "max_distance",
    "min_area",
    "max_area",
    "power",
    "disappear_weight",
    "appear_weight",
    "division_weight",
    "max_neighbors",
    "distance_weight",
    "min_frontier",
    "sigma",
]
MANY_CONFIGS = 200


def parse_args():
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("grid_dir", type=Path, help="folder for this grid's runs")
    p.add_argument(
        "--param",
        nargs="+",
        action="append",
        required=True,
        metavar=("NAME", "VALUE"),
        help="a setting and its values, reference value first; repeat for each setting",
    )
    return p.parse_args()


def main():
    """Build the list of combinations and write configs.csv and configs.txt."""
    a = parse_args()
    names = [param[0] for param in a.param]
    value_lists = [param[1:] for param in a.param]
    for name, values in zip(names, value_lists):
        if name not in SETTINGS:
            raise SystemExit(f"unknown setting '{name}'; choose from {SETTINGS}")
        if not values:
            raise SystemExit(f"--param {name} needs at least one value")
    if len(set(names)) != len(names):
        raise SystemExit("each setting may be given only once")

    rows = []
    for i, values in enumerate(itertools.product(*value_lists)):
        options = " ".join(f"--{n} {v}" for n, v in zip(names, values))
        rows.append(
            {"config_id": f"c{i:03d}", **dict(zip(names, values)), "options": options}
        )
    configs = pd.DataFrame(rows)

    a.grid_dir.mkdir(parents=True, exist_ok=True)
    configs.to_csv(a.grid_dir / "configs.csv", index=False)
    lines = [f"{row['config_id']} {row['options']}" for row in rows]
    (a.grid_dir / "configs.txt").write_text("\n".join(lines) + "\n")

    print(configs.drop(columns="options").to_string(index=False))
    print(f"\n{len(rows)} configurations written to {a.grid_dir}")
    print("c000 is the reference (the first value of every setting).")
    print(f"Submit with: sbatch --array=0-{len(rows) - 1}%10 jobs/ultrack_grid.sh ...")
    if len(rows) > MANY_CONFIGS:
        print(
            f"Warning: more than {MANY_CONFIGS} configurations; consider fewer values."
        )


if __name__ == "__main__":
    main()
