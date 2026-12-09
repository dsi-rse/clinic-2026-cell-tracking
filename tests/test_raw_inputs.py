"""Check raw-frame loading, label saving and input summaries."""

import numpy as np
import pytest
import tifffile

from cell_tracking.raw_inputs import (
    count_labels_per_frame,
    load_raw_frames,
    require_env_paths,
    run_paths,
    save_label_frames,
    summarize_ultrack_inputs,
)

FRAME_COUNT = 5


def _write_frames(directory):
    """Write five small raw frames t000.tif to t004.tif."""
    directory.mkdir()
    for frame in range(FRAME_COUNT):
        tifffile.imwrite(directory / f"t{frame:03d}.tif", np.full((4, 6), frame))


def test_load_raw_frames_selects_by_frame_number(tmp_path):
    """Load a bounded range and an open-ended range."""
    _write_frames(tmp_path / "01")
    images, frames = load_raw_frames(tmp_path / "01", 1, 3)
    all_images, all_frames = load_raw_frames(tmp_path / "01")

    assert frames == [1, 2]
    assert images.shape == (2, 4, 6)
    assert len(all_frames) == FRAME_COUNT
    assert all_images[-1].max() == FRAME_COUNT - 1


def test_load_raw_frames_rejects_missing_frames(tmp_path):
    """A bounded range past the end of the sequence is an error."""
    _write_frames(tmp_path / "01")
    with pytest.raises(ValueError, match="Expected"):
        load_raw_frames(tmp_path / "01", 3, 8)


def test_require_env_paths(monkeypatch, tmp_path):
    """Return set variables as paths and name any that are missing."""
    monkeypatch.setenv("CTC_ROOT", str(tmp_path))
    monkeypatch.delenv("ULTRACK_RUN_ROOT", raising=False)

    assert require_env_paths(["CTC_ROOT"])["CTC_ROOT"] == tmp_path
    with pytest.raises(RuntimeError, match="ULTRACK_RUN_ROOT"):
        require_env_paths(["CTC_ROOT", "ULTRACK_RUN_ROOT"])


def test_save_and_count_labels(tmp_path):
    """Labels are saved as uint16 masks and counted per frame."""
    labels = np.zeros((2, 4, 4), dtype=np.int32)
    labels[0, :2, :2] = 1
    labels[1, :2, :2] = 1
    labels[1, 2:, 2:] = 7
    save_label_frames(labels, [12, 13], tmp_path / "labels")

    saved = tifffile.imread(tmp_path / "labels" / "mask013.tif")
    assert saved.dtype == np.uint16
    assert count_labels_per_frame(labels, [12, 13]) == {12: 1, 13: 2}


def test_summarize_ultrack_inputs_handles_3d():
    """Summaries average over every spatial axis, 2D or 3D."""
    foreground = np.zeros((2, 3, 4, 4), dtype=bool)
    foreground[1] = True
    contours = np.ones((2, 3, 4, 4), dtype=np.float32)
    summary = summarize_ultrack_inputs([0, 1], foreground, contours)

    assert summary["foreground fraction"].tolist() == [0.0, 1.0]
    assert summary["contour mean"].tolist() == [1.0, 1.0]


def test_run_paths(monkeypatch, tmp_path):
    """Build the raw, gold and run folders from the environment."""
    monkeypatch.setenv("CTC_ROOT", str(tmp_path / "data"))
    monkeypatch.setenv("ULTRACK_RUN_ROOT", str(tmp_path / "runs"))
    monkeypatch.setenv("KERAS_HOME", str(tmp_path / "keras"))
    paths = run_paths("Fluo-X", "02", "my-run", extra_env=("KERAS_HOME",))

    assert paths["raw"] == tmp_path / "data" / "ctc" / "Fluo-X" / "02"
    assert paths["gt_seg"] == tmp_path / "data" / "ctc" / "Fluo-X" / "02_GT" / "SEG"
    assert paths["run_dir"] == tmp_path / "runs" / "my-run"
    assert paths["KERAS_HOME"] == tmp_path / "keras"
