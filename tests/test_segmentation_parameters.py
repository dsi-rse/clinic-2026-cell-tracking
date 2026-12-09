"""Validate experiment identity, input alignment, and durable resume behavior."""

import json

import numpy as np
import pytest
import tifffile

from cell_tracking.segmentation_parameters import load_plan, run_stage, write_json


def test_plan_rejects_duplicate_ids_and_misspelled_settings(tmp_path):
    """Prevent silent parameter typos and output collisions."""
    path = tmp_path / "plan.json"
    experiment = {"id": "test", "method": "stardist", "sequence": "01"}
    write_json(path, {"experiments": [experiment, experiment]})
    with pytest.raises(ValueError, match="Duplicate"):
        load_plan(path)
    write_json(path, {"experiments": [{**experiment, "nms_threshold": 0.4}]})
    with pytest.raises(ValueError, match="Unknown"):
        load_plan(path)


def test_frame_resume_and_changed_experiment_rejection(tmp_path, monkeypatch):
    """Resume generation after interruption without rewriting finished masks."""
    monkeypatch.setattr(
        "cell_tracking.segmentation_parameters.version", lambda name: "test"
    )
    raw = tmp_path / "raw"
    raw.mkdir()
    image = np.zeros((40, 40), dtype=np.uint16)
    image[10:30, 10:30] = 100
    for frame in range(2):
        tifffile.imwrite(raw / f"t{frame:03d}.tif", image)
    experiment = {
        "id": "filled",
        "method": "holefilled",
        "sequence": "01",
        "dataset": "test",
        "raw_dir": str(raw),
        "image_sigma": 0,
    }
    root = tmp_path / "runs"
    run_stage(experiment, "generate", root, False, None, 1)
    first = root / "filled/labels/mask000.tif"
    first_bytes = first.read_bytes()
    first_time = first.stat().st_mtime_ns
    (root / "filled/labels/mask001.tif").write_bytes(b"interrupted")
    run_stage(experiment, "generate", root, True, None, 1)
    assert first.read_bytes() == first_bytes
    assert first.stat().st_mtime_ns == first_time
    tifffile.imread(root / "filled/labels/mask001.tif")
    assert (
        json.loads((root / "filled/generate.json").read_text())["status"] == "complete"
    )
    with pytest.raises(ValueError, match="settings changed"):
        run_stage({**experiment, "image_sigma": 0.5}, "generate", root, True, None, 1)


def test_tracking_retry_preserves_attempts_and_skips_finished_work(
    tmp_path, monkeypatch
):
    """An interrupted solver attempt must not overwrite an earlier attempt."""
    monkeypatch.setattr(
        "cell_tracking.segmentation_parameters.version", lambda name: "test"
    )
    raw = tmp_path / "raw"
    labels = tmp_path / "labels"
    raw.mkdir()
    labels.mkdir()
    image = np.ones((8, 8), dtype=np.uint16)
    tifffile.imwrite(raw / "t000.tif", image)
    tifffile.imwrite(labels / "mask000.tif", image)
    experiment = {
        "id": "track",
        "method": "cellpose",
        "sequence": "01",
        "dataset": "test",
        "raw_dir": str(raw),
        "label_dirs": {"cellpose": str(labels)},
    }
    config = tmp_path / "config.toml"
    config.write_text("baseline")
    root = tmp_path / "runs"

    def interrupted(*args):
        raise RuntimeError("Job interrupted")

    monkeypatch.setattr(
        "cell_tracking.segmentation_parameters.run_tracking", interrupted
    )
    with pytest.raises(RuntimeError, match="interrupted"):
        run_stage(experiment, "track", root, False, config, 1)

    def completed(experiment, labels, attempt, config_path):
        result = attempt / "01_RES"
        result.mkdir()
        tifffile.imwrite(result / "mask000.tif", image)
        (result / "res_track.txt").write_text("1 0 0 0\n")
        return result

    monkeypatch.setattr("cell_tracking.segmentation_parameters.run_tracking", completed)
    run_stage(experiment, "track", root, True, config, 1)
    assert (root / "track/tracking/attempt-001").is_dir()
    assert (root / "track/tracking/attempt-002/01_RES").is_dir()
    monkeypatch.setattr(
        "cell_tracking.segmentation_parameters.run_tracking", interrupted
    )
    run_stage(experiment, "track", root, True, config, 1)
    config.write_text("changed baseline")
    with pytest.raises(ValueError, match="config changed"):
        run_stage(experiment, "track", root, True, config, 1)
