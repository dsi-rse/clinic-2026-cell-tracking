"""Smoke-test the notebook figures on small 2D and 3D arrays."""

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import tifffile  # noqa: E402

from cell_tracking import notebook_plots  # noqa: E402
from cell_tracking.gold_comparison import find_gold_slices  # noqa: E402


def test_2d_figures(tmp_path):
    """Every 2D figure builds and saves without error."""
    images = np.random.default_rng(0).random((2, 12, 12))
    labels = np.zeros((2, 12, 12), dtype=np.int32)
    labels[:, 2:6, 2:6] = 1
    foreground = labels > 0
    tifffile.imwrite(tmp_path / "man_seg001.tif", labels[1].astype(np.uint16))
    gold = find_gold_slices(tmp_path, [0, 1])

    figures = [
        notebook_plots.plot_raw_frames(images, [0, 1], "raw"),
        notebook_plots.plot_ultrack_inputs(images, foreground, images, [0, 1], "x"),
        notebook_plots.plot_gold_comparison(images, foreground, gold, "gold"),
        notebook_plots.plot_boundary_overlay(images, foreground, gold, "edges"),
        notebook_plots.plot_instance_labels(images, labels, [0, 1], [1]),
        notebook_plots.plot_gold_instances(images, labels, gold),
        notebook_plots.plot_label_inputs(images, labels, foreground, images, [0, 1]),
        notebook_plots.plot_result_labels(images[0], labels[0], "result"),
    ]
    notebook_plots.save_figure(figures[0], tmp_path / "out" / "raw.png")

    assert all(figure is not None for figure in figures)
    assert (tmp_path / "out" / "raw.png").is_file()


def test_3d_figures_and_missing_gold(tmp_path):
    """3D stacks use a middle slice; no gold files gives no figure."""
    volumes = np.random.default_rng(1).random((1, 5, 12, 12))
    assert notebook_plots.plot_raw_frames(volumes, [0], "raw") is not None
    assert notebook_plots.plot_result_labels(volumes[0], volumes[0], "r") is not None
    assert notebook_plots.plot_gold_comparison(volumes, volumes > 0, [], "g") is None
