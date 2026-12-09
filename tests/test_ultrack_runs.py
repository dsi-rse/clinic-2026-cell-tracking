"""Check run settings, CTC result checks and official-run commands."""

import numpy as np
import pytest
import tifffile

from cell_tracking.ultrack_runs import (
    benchmark_run_settings,
    check_ctc_result,
    load_result_frame,
    official_run_commands,
    official_submission_paths,
)


def test_benchmark_run_settings_keeps_existing_run_names():
    """Run names match the folders used by earlier StarDist runs."""
    subset = benchmark_run_settings("hela", "01", "stardist", "subset")
    full = benchmark_run_settings("hela", "02", "stardist", "full")

    assert subset["run_name"] == "hela-seq01-t012-016-stardist"
    assert subset["ctc_output_name"] == "subset_RES"
    assert (subset["frame_start"], subset["frame_stop"]) == (12, 17)
    assert full["run_name"] == "hela-seq02-full-stardist"
    assert full["ctc_output_name"] == "02_RES"
    assert full["frame_stop"] is None
    with pytest.raises(ValueError, match="run_mode"):
        benchmark_run_settings("hela", "01", "stardist", "partial")


def test_check_ctc_result(tmp_path):
    """A result is complete only with every mask and a lineage file."""
    result_dir = tmp_path / "01_RES"
    assert not check_ctc_result(result_dir, 2)

    result_dir.mkdir()
    for frame in range(2):
        tifffile.imwrite(result_dir / f"mask{frame:03d}.tif", np.zeros((3, 3)))
    assert not check_ctc_result(result_dir, 2)

    (result_dir / "res_track.txt").write_text("1 0 1 0\n")
    assert check_ctc_result(result_dir, 2)


def test_load_result_frame(tmp_path):
    """Return None until the mask exists, then the raw and result pair."""
    (tmp_path / "raw").mkdir()
    (tmp_path / "res").mkdir()
    tifffile.imwrite(
        tmp_path / "raw" / "t000.tif", np.ones((2, 3, 3)), photometric="minisblack"
    )
    assert load_result_frame(tmp_path / "raw", tmp_path / "res", 0) is None

    tifffile.imwrite(
        tmp_path / "res" / "mask000.tif", np.zeros((2, 3, 3)), photometric="minisblack"
    )
    raw, labels = load_result_frame(tmp_path / "raw", tmp_path / "res", 0)
    assert raw.shape == labels.shape


def test_official_run_commands_stage_only_the_raw_sequence(tmp_path):
    """The official script reads a private staging folder, not shared data."""
    paths = official_submission_paths(
        tmp_path / "ctc-root", tmp_path / "run", tmp_path / "repo", "Fluo-X", "01"
    )
    commands = official_run_commands(paths, "01")

    assert paths.result_dir == tmp_path / "run" / "data" / "Fluo-X" / "01_RES"
    assert commands[2].startswith("ln -s ")
    assert commands[2].endswith(str(tmp_path / "run" / "data" / "Fluo-X" / "01"))
    assert commands[-1].endswith("bash Fluo-X-01.sh")
