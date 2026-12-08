"""Compare an Ultrack grid across regions and pick one recommended configuration.

Reads <grid_dir>/configs.csv and <grid_dir>/<config_id>/<region>/scores.csv
(written by make_ultrack_grid.py and jobs/ultrack_grid.sh). Several grid folders
can be compared at once, for example one per Cellpose model; each run is then
named <grid folder name>/<config_id>, e.g. cyto3/c000.

Selection rule (decided before looking at the results):
  1. drop runs that are missing a region, or that score more than --max_loss
     CTB below the reference in ANY region;
  2. find the highest mean CTB across regions among the remaining runs;
  3. of the runs within --tie of that mean, pick the one that changes the fewest
     settings from the reference (then the one with the higher mean CTB).

CTB = (SEG + TRA) / 2, the overall Cell Tracking Benchmark score.

Example:
  python scripts/cls/compare_grid_scores.py \
      runs/ultrack/CLS-grid/cyto3 runs/ultrack/CLS-grid/cyto2 --reference cyto3/c000
"""

import argparse
import json
from pathlib import Path

import pandas as pd

METRICS = ["DET", "SEG", "TRA", "CTB"]
TOP_N = 10


def parse_args():
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("grid_dirs", type=Path, nargs="+", help="one or more grid folders")
    p.add_argument(
        "--reference", required=True, help="the current settings, e.g. cyto3/c000"
    )
    p.add_argument(
        "--max_loss",
        type=float,
        default=0.01,
        help="largest CTB drop allowed in any region (default 0.01)",
    )
    p.add_argument(
        "--tie",
        type=float,
        default=0.005,
        help="mean-CTB difference treated as a tie (default 0.005)",
    )
    p.add_argument(
        "--out_dir", type=Path, help="where to save the tables (default: first grid_dir)"
    )
    return p.parse_args()


def read_scores(path):
    """Read the first row of one scores.csv and add CTB = (SEG + TRA) / 2."""
    # ctc_evaluate separates values with ";" (sep=None detects the separator)
    scores = pd.read_csv(path, sep=None, engine="python").iloc[[0]]
    if "SEG" in scores.columns and "TRA" in scores.columns:
        scores["CTB"] = (scores["SEG"] + scores["TRA"]) / 2
    return scores


def load_grid(grid_dir):
    """Return (configs table, one row per run and region with its scores)."""
    configs = pd.read_csv(grid_dir / "configs.csv")
    configs.insert(0, "grid", grid_dir.name)
    configs.insert(0, "run", grid_dir.name + "/" + configs["config_id"])

    rows = []
    for path in sorted(grid_dir.glob("*/*/scores.csv")):
        scores = read_scores(path)
        scores["config_id"] = path.parent.parent.name
        scores["region"] = path.parent.name
        rows.append(scores)
    if not rows:
        raise SystemExit(f"no <config>/<region>/scores.csv found in {grid_dir}")
    results = pd.concat(rows, ignore_index=True)
    return configs, results.merge(configs, on="config_id")


def choose(ctb, reference, n_changed, max_loss, tie):
    """Apply the selection rule to a run x region table of CTB scores."""
    change = ctb.sub(ctb.loc[reference], axis=1)
    allowed = ctb.notna().all(axis=1) & (change.min(axis=1) >= -max_loss)
    mean = ctb.mean(axis=1)[allowed]
    close = mean[mean >= mean.max() - tie].index
    ranking = pd.DataFrame({"n_changed": n_changed[close], "mean": mean[close]})
    return ranking.sort_values(["n_changed", "mean"], ascending=[True, False]).index[0]


def plain(value):
    """Turn a numpy number into a plain Python value, for JSON."""
    return value.item() if hasattr(value, "item") else value


def main():
    """Build the comparison tables, print them and save the recommendation."""
    a = parse_args()
    out_dir = a.out_dir or a.grid_dirs[0]
    loaded = [load_grid(d) for d in a.grid_dirs]
    configs = pd.concat([c for c, _ in loaded], ignore_index=True).set_index("run")
    results = pd.concat([r for _, r in loaded], ignore_index=True)
    params = [c for c in configs.columns if c not in ("grid", "config_id", "options")]
    metrics = [m for m in METRICS if m in results.columns]
    if "CTB" not in results.columns:
        raise SystemExit("scores.csv has no SEG and TRA columns, so CTB can't be computed")
    if a.reference not in configs.index:
        raise SystemExit(f"reference '{a.reference}' not found; runs look like cyto3/c000")
    results.to_csv(out_dir / "grid_all_scores.csv", index=False)

    # 1. One row per run: CTB in each region, its mean and its worst change
    ctb = results.pivot_table(index="run", columns="region", values="CTB")
    regions = list(ctb.columns)
    change = ctb.sub(ctb.loc[a.reference], axis=1)
    reference = configs.loc[a.reference]
    n_changed = sum(
        (configs[c].astype(str) != str(reference[c])).astype(int)
        for c in ["grid", *params]
    )
    summary = ctb.add_prefix("CTB_")
    summary["mean_CTB"] = ctb.mean(axis=1)
    summary["worst_change"] = change.min(axis=1)
    summary["n_changed"] = n_changed
    summary = summary.join(configs["options"]).sort_values("mean_CTB", ascending=False)
    summary.to_csv(out_dir / "grid_summary.csv")
    print(f"Regions: {', '.join(regions)}    Reference: {a.reference}")
    print(f"\nTop {TOP_N} runs by mean CTB across regions:")
    print(summary.head(TOP_N).round(3).to_string())

    # 2. Which values of each setting score best, averaged over everything else
    print("\nMean CTB for each value of each setting (averaged over all other settings):")
    for name in ["grid", *params]:
        if results[name].nunique() < 2:
            continue
        effect = results.pivot_table(index=name, columns="region", values="CTB")
        effect["all"] = effect.mean(axis=1)
        spread = effect["all"].max() - effect["all"].min()
        print(f"\n{name}   (best - worst = {spread:.3f})")
        print(effect.round(3).to_string())

    # 3. Apply the selection rule
    chosen = choose(ctb, a.reference, n_changed, a.max_loss, a.tie)
    pair = results[results["run"].isin([a.reference, chosen])]
    table = pair.pivot_table(index=["region", "run"], values=metrics)[metrics]
    print(f"\nRecommended: {chosen}   ({configs.loc[chosen, 'options']})")
    if chosen == a.reference:
        print("No run beat the reference by more than the tie margin; keep the reference.")
    print(table.round(3).to_string())

    # 4. Leave-one-region-out check: choose without a region, then score on it
    if len(regions) > 1:
        print("\nLeave-one-region-out check (settings chosen WITHOUT the region shown):")
        for region in regions:
            others = [r for r in regions if r != region]
            pick = choose(ctb[others], a.reference, n_changed, a.max_loss, a.tie)
            print(
                f"  {region}: chosen {pick:>12}  CTB {ctb.loc[pick, region]:.3f}  "
                f"(reference {ctb.loc[a.reference, region]:.3f}, "
                f"change {change.loc[pick, region]:+.3f})"
            )

    recommendation = {
        "recommended_run": chosen,
        "cellpose_labels_from": configs.loc[chosen, "grid"],
        "ultrack_options": configs.loc[chosen, "options"],
        "settings": {c: plain(configs.loc[chosen, c]) for c in params},
        "reference_run": a.reference,
        "selection_rule": (
            f"highest mean CTB over {len(regions)} regions; no region more than "
            f"{a.max_loss} CTB below the reference; ties within {a.tie} go to the "
            "fewest changes from the reference"
        ),
        "scores": {
            region: {
                run: {m: round(float(table.loc[(region, run), m]), 4) for m in metrics}
                for run in {a.reference, chosen}
            }
            for region in regions
        },
        "note": "Scores are on the same regions used to choose the settings, "
        "not an independent test on a new movie.",
    }
    out_json = out_dir / "recommended_settings.json"
    out_json.write_text(json.dumps(recommendation, indent=1))
    print(f"\nSaved {out_dir / 'grid_all_scores.csv'}, {out_dir / 'grid_summary.csv'}")
    print(f"Saved {out_json}")


if __name__ == "__main__":
    main()