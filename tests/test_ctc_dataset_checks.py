"""Check the CTC dataset tables on a tiny fake dataset."""

import numpy as np
import tifffile

from cell_tracking.ctc_dataset_checks import (
    annotation_coverage_table,
    collect_files,
    directory_table,
    file_count_table,
    frame_number,
    lineage_table,
    metadata_table,
)

DATASETS = {"Fluo-Fake3D": 3}
SEQUENCES = ("01",)
RAW_FRAMES = 3


def _make_dataset(root):
    """Write 3 raw volumes, one gold z-slice and a lineage file."""
    dataset = root / "Fluo-Fake3D"
    (dataset / "01").mkdir(parents=True)
    (dataset / "01_GT" / "SEG").mkdir(parents=True)
    (dataset / "01_GT" / "TRA").mkdir(parents=True)
    for frame in range(RAW_FRAMES):
        tifffile.imwrite(
            dataset / "01" / f"t{frame:03d}.tif",
            np.zeros((4, 8, 8)),
            photometric="minisblack",
        )
    tifffile.imwrite(dataset / "01_GT/SEG/man_seg_001_002.tif", np.zeros((8, 8)))
    (dataset / "01_GT/TRA/man_track.txt").write_text("1 0 2 0\n2 1 2 1\n")


def test_frame_number_reads_slice_annotations(tmp_path):
    """The time index of a 3D z-slice is its first number."""
    assert frame_number(tmp_path / "man_seg_001_007.tif") == 1
    assert frame_number(tmp_path / "man_seg012.tif") == 12  # noqa: PLR2004


def test_tables_on_fake_dataset(tmp_path):
    """Every table reflects the fake dataset's folders and files."""
    _make_dataset(tmp_path)
    group_files = collect_files(tmp_path, DATASETS, SEQUENCES)

    folders = directory_table(tmp_path, DATASETS, SEQUENCES)
    counts = file_count_table(group_files).set_index("file group")["count"]
    metadata = metadata_table(DATASETS, group_files).set_index("file group")
    coverage = annotation_coverage_table(group_files).set_index("annotation")
    lineage = lineage_table(tmp_path, DATASETS, SEQUENCES)

    assert folders.loc[0, "GT/SEG"]
    assert not folders.loc[0, "ST/SEG"]
    assert counts["raw"] == RAW_FRAMES
    assert metadata.loc["GT segmentation", "shape matches expected raw plane/volume"]
    assert metadata.loc["raw", "expected raw dimensions"]
    assert coverage.loc["GT segmentation", "annotations without raw frame"] == []
    assert lineage.loc[0, "lineage records"] == 2  # noqa: PLR2004
    assert lineage.loc[0, "four fields per row"]
