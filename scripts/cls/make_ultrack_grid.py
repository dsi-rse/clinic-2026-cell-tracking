"""Set up an Ultrack settings grid for jobs/ultrack_grid.sh.

Give each setting with --param, followed by its values. Put the current
(reference) value FIRST in every list: configuration c000 is then the reference.
By default every combination is written; with --one_at_a_time, each run changes
only one setting from the reference.

The runs use scripts/ultrack/run_2d_benchmark.py, which needs the raw frames as
tNNN.tif files and the labels as maskNNN.tif files. A regions file lists, for
each region, its raw movie, its labels and its ground truth; stacks (one
T x Y x X TIFF) are split into those per-frame files here, once.

Writes in grid_dir:
  configs.csv - one row per configuration (read by compare_grid_scores.py)
  configs.txt - one line per configuration: "<config_id> <options>" (for the job)
  regions.txt - one line per region: "<region> <frames dir> <labels dir> <gt dir>"
  inputs/ - per-frame copies of any stacks given in the regions file

Example usage:
  python scripts/cls/make_ultrack_grid.py runs/ultrack/CLS-grid/cyto3 \
      --regions regions_cyto3.txt --param contour_sigma 1 \
      --param max_distance 35 25 50 --param power 4 2 1
"""

import argparse
import itertools
from pathlib import Path

import pandas as pd
import tifffile

# Settings that scripts/ultrack/run_2d_benchmark.py accepts
SETTINGS = ["max_distance", "min_area", "power", "disappear_weight", "contour_sigma"]
MANY_CONFIGS = 200
REGION_COLUMNS = 4  # region, raw movie, labels, ground truth


def parse_args():
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("grid_dir", type=Path, help="folder for this grid's runs")
    p.add_argument(
        "--regions",
        type=Path,
        required=True,
        help="file with one line per region: <name> <raw movie> <labels> <gt|none>",
    )
    p.add_argument(
        "--param",
        nargs="+",
        action="append",
        required=True,
        metavar=("NAME", "VALUE"),
        help="a setting and its values, reference value first; repeat for each setting",
    )
    p.add_argument(
        "--one_at_a_time",
        action="store_true",
        help="change one setting at a time from the reference, not every combination",
    )
    return p.parse_args()


def make_configs(names, value_lists, one_at_a_time):
    """Return a list of {setting: value} dicts, the reference first."""
    if not one_at_a_time:
        return [dict(zip(names, values)) for values in itertools.product(*value_lists)]
    reference = {name: values[0] for name, values in zip(names, value_lists)}
    configs = [reference]
    for name, values in zip(names, value_lists):
        configs += [{**reference, name: value} for value in values[1:]]
    return configs


def as_frame_folder(path, folder, prefix):
    """Return a folder of <prefix>NNN.tif files, splitting a stack into it if needed."""
    if path.is_dir():
        return path
    folder.mkdir(parents=True, exist_ok=True)
    for t, frame in enumerate(tifffile.imread(path)):
        tifffile.imwrite(folder / f"{prefix}{t:03d}.tif", frame)
    return folder


def prepare_regions(regions_file, grid_dir):
    """Split stacked inputs into per-frame files and write grid_dir/regions.txt."""
    lines = []
    for line in regions_file.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != REGION_COLUMNS:
            raise SystemExit(f"need 4 columns (name raw labels gt) in: {line}")
        name, raw, labels, gt = parts
        inputs = grid_dir / "inputs" / name
        frames_dir = as_frame_folder(Path(raw), inputs / "frames", "t")
        labels_dir = as_frame_folder(Path(labels), inputs / "labels", "mask")
        lines.append(f"{name} {frames_dir.resolve()} {labels_dir.resolve()} {gt}")
        print(f"region {name}: frames {frames_dir}, labels {labels_dir}")
    (grid_dir / "regions.txt").write_text("\n".join(lines) + "\n")


def main():
    """Write configs.csv, configs.txt and regions.txt for the grid."""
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
    for i, config in enumerate(make_configs(names, value_lists, a.one_at_a_time)):
        # run_2d_benchmark.py spells its options with dashes, e.g. --max-distance
        options = " ".join(f"--{n.replace('_', '-')} {v}" for n, v in config.items())
        rows.append({"config_id": f"c{i:03d}", **config, "options": options})
    configs = pd.DataFrame(rows)

    a.grid_dir.mkdir(parents=True, exist_ok=True)
    configs.to_csv(a.grid_dir / "configs.csv", index=False)
    lines = [f"{row['config_id']} {row['options']}" for row in rows]
    (a.grid_dir / "configs.txt").write_text("\n".join(lines) + "\n")
    prepare_regions(a.regions, a.grid_dir)

    print(configs.drop(columns="options").to_string(index=False))
    print(f"\n{len(rows)} configurations written to {a.grid_dir}")
    print("c000 is the reference (the first value of every setting).")
    print(
        f"Submit with: sbatch --array=0-{len(rows) - 1}%10 jobs/ultrack_grid.sh {a.grid_dir}"
    )
    if len(rows) > MANY_CONFIGS:
        print(
            f"Warning: more than {MANY_CONFIGS} configurations; consider fewer values."
        )


if __name__ == "__main__":
    main()
