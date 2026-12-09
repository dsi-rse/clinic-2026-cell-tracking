"""Check gold-object matching and gold-file discovery on small synthetic masks."""

import numpy as np
import tifffile

from cell_tracking.gold_comparison import (
    compare_foreground_to_gold,
    find_gold_slices,
    gold_object_overlap,
    summarize_gold_overlap,
)

HALF_COVERAGE = 0.5
GOLD_AREA = 16


def _gold_and_foreground():
    """Two 4x4 gold cells: one fully detected, one half detected."""
    gold = np.zeros((10, 10), dtype=np.uint16)
    gold[0:4, 0:4] = 1
    gold[6:10, 6:10] = 2
    detected = np.zeros((10, 10), dtype=bool)
    detected[0:4, 0:4] = True
    detected[6:8, 6:10] = True
    return gold, detected


def test_gold_object_overlap_reports_coverage_and_iou():
    """Score a perfect match and a half-covered object."""
    gold, detected = _gold_and_foreground()
    records = gold_object_overlap(gold, detected, min_coverage=HALF_COVERAGE)

    assert [record["gold area"] for record in records] == [GOLD_AREA, GOLD_AREA]
    assert records[0]["gold coverage"] == 1.0
    assert records[0]["IoU"] == 1.0
    assert records[1]["gold coverage"] == HALF_COVERAGE
    assert records[1]["IoU"] == HALF_COVERAGE
    assert all(record["matched"] for record in records)


def test_gold_object_overlap_handles_missed_object():
    """An object with no detected pixels gets zero coverage and IoU."""
    gold, _ = _gold_and_foreground()
    records = gold_object_overlap(gold, np.zeros_like(gold, dtype=bool), 0.5)

    assert all(record["gold coverage"] == 0 for record in records)
    assert not any(record["matched"] for record in records)


def test_compare_and_summarize_2d(tmp_path):
    """Find a 2D gold file, compare it, and summarize per frame."""
    gold, detected = _gold_and_foreground()
    tifffile.imwrite(tmp_path / "man_seg012.tif", gold)
    gold_slices = find_gold_slices(tmp_path, [12, 13])
    results = compare_foreground_to_gold(detected[None], gold_slices)
    summary = summarize_gold_overlap(results)

    assert len(gold_slices) == 1
    assert "z slice" not in results
    assert summary.loc[0, "annotated_objects"] == len(results)


def test_find_and_compare_3d_slices(tmp_path):
    """3D gold z-slices are matched to the right plane of the volume."""
    gold, detected = _gold_and_foreground()
    tifffile.imwrite(tmp_path / "man_seg_000_002.tif", gold)
    volume = np.zeros((1, 4, 10, 10), dtype=bool)
    volume[0, 2] = detected
    gold_slices = find_gold_slices(tmp_path, [0], is_3d=True)
    results = compare_foreground_to_gold(volume, gold_slices)

    assert gold_slices[0].z == 2  # noqa: PLR2004
    assert results["z slice"].tolist() == [2, 2]
    assert results["gold coverage"].tolist() == [1.0, HALF_COVERAGE]


def test_find_gold_slices_only_frames(tmp_path):
    """Only the requested frames are searched."""
    gold, _ = _gold_and_foreground()
    for frame in (12, 13):
        tifffile.imwrite(tmp_path / f"man_seg{frame:03d}.tif", gold)
    gold_slices = find_gold_slices(tmp_path, [12, 13], only_frames=[13])

    assert [(gold.index, gold.frame) for gold in gold_slices] == [(1, 13)]
