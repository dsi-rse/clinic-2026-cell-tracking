"""Track an existing label movie with Ultrack, using the settings we sweep.

This is like cls_2d_pipeline.py, but it skips loading the movie and running
Cellpose. It reads a T x Y x X label TIFF (for example cellpose_labels.tif from
a baseline run) and only runs Ultrack. It also adds two Ultrack settings that
cls_2d_pipeline.py leaves at their defaults: --power and --disappear_weight.

Example:
  python scripts/cls/ultrack_from_labels.py \
      runs/ultrack/Fluo-N2DH-GOWT1/baseline/01/cellpose_labels.tif \
      runs/ultrack/Fluo-N2DH-GOWT1/sweep/01/power_2 --power 2
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import tifffile


def parse_args():
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("labels", type=Path, help="T x Y x X labels TIFF")
    p.add_argument("out_dir", type=Path)
    p.add_argument("--min_area", type=int, default=20, help="smallest segment (pixels)")
    p.add_argument(
        "--max_area", type=int, default=100_000, help="largest segment (pixels)"
    )
    p.add_argument(
        "--max_distance", type=float, default=15.0, help="max link distance (px)"
    )
    p.add_argument(
        "--power",
        type=float,
        help="exponent applied to the link and segment weights "
        "(default: Ultrack's own value, 4)",
    )
    p.add_argument(
        "--disappear_weight",
        type=float,
        help="penalty for ending a track; more negative = tracks end less often "
        "(default: Ultrack's own value, -0.001)",
    )
    # Other Ultrack settings that may be worth testing in a grid.
    # They default to None, which keeps Ultrack's own value.
    p.add_argument(
        "--appear_weight", type=float, help="penalty for starting a track"
    )
    p.add_argument(
        "--division_weight", type=float, help="penalty for a cell division"
    )
    p.add_argument(
        "--max_neighbors",
        type=int,
        help="most candidate links per segment (Ultrack default 5)",
    )
    p.add_argument(
        "--distance_weight",
        type=float,
        help="extra penalty on long links (Ultrack default 0 = none)",
    )
    p.add_argument(
        "--min_frontier",
        type=float,
        help="merge touching candidates whose shared border is weaker than this",
    )
    p.add_argument("--solver", default="CBC", choices=["CBC", "GUROBI"])
    p.add_argument("--sigma", type=float, default=1.0, help="contour smoothing")
    return p.parse_args()


def run_ultrack(labels, a):
    """Track a label stack with Ultrack; return (tracks table, tracked labels)."""
    from ultrack import MainConfig, Tracker

    config = MainConfig()
    config.data_config.working_dir = a.out_dir / "ultrack"
    config.data_config.working_dir.mkdir(parents=True, exist_ok=True)
    config.segmentation_config.min_area = a.min_area
    config.segmentation_config.max_area = a.max_area
    config.linking_config.max_distance = a.max_distance
    config.tracking_config.solver_name = a.solver
    # The two settings cls_2d_pipeline.py does not expose.
    # Only change them when given, so the default run matches cls_2d_pipeline.py.
    if a.power is not None:
        config.tracking_config.link_function = "power"
        config.tracking_config.power = a.power
    if a.disappear_weight is not None:
        config.tracking_config.disappear_weight = a.disappear_weight
    # Other optional settings, also left at Ultrack's defaults unless given
    if a.appear_weight is not None:
        config.tracking_config.appear_weight = a.appear_weight
    if a.division_weight is not None:
        config.tracking_config.division_weight = a.division_weight
    if a.max_neighbors is not None:
        config.linking_config.max_neighbors = a.max_neighbors
    if a.distance_weight is not None:
        config.linking_config.distance_weight = a.distance_weight
    if a.min_frontier is not None:
        config.segmentation_config.min_frontier = a.min_frontier

    tracker = Tracker(config)
    tracker.track(labels=labels, sigma=a.sigma, overwrite="all")
    tracks_df, _ = tracker.to_tracks_layer()
    tracked = np.asarray(tracker.to_zarr(tracks_df=tracks_df))
    tracker.to_ctc(a.out_dir / "ctc" / "01_RES", overwrite=True)
    return tracks_df, tracked, config


def main():
    """Run Ultrack on the labels and save the outputs."""
    a = parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    start = time.time()

    labels = tifffile.imread(str(a.labels)).astype(np.uint32)
    print(f"labels used: {labels.shape} (T, Y, X)")

    tracks_df, tracked, config = run_ultrack(labels, a)
    tracks_df.to_csv(a.out_dir / "tracks.csv", index=False)
    tifffile.imwrite(str(a.out_dir / "tracked_labels.tif"), tracked.astype(np.uint32))

    settings = {
        "args": {k: str(v) for k, v in vars(a).items()},
        "labels_shape": list(labels.shape),
        "n_tracks": int(tracks_df["track_id"].nunique()),
        "seconds_total": round(time.time() - start, 1),
        "ultrack_config": json.loads(config.model_dump_json(by_alias=True)),
    }
    (a.out_dir / "settings.json").write_text(json.dumps(settings, indent=1))
    print(f"{settings['n_tracks']} tracks; outputs in {a.out_dir}")


if __name__ == "__main__":
    main()