"""Check the folder layout, file counts and metadata of CTC datasets.

These checks read file names and TIFF headers only; they never load whole
image arrays. Each table function returns one ``pandas`` row per dataset and
sequence (and file group where relevant).
"""

import re
from pathlib import Path

import pandas as pd
from tifffile import TiffFile

INDEX_VALUES = re.compile(r"\d+")
SLICE_SEGMENTATION_INDEX_COUNT = 2
LINEAGE_FIELD_COUNT = 4
FILE_GROUPS = {
    "raw": ("{sequence}", "t*.tif"),
    "GT segmentation": ("{sequence}_GT/SEG", "man_seg*.tif"),
    "GT tracking": ("{sequence}_GT/TRA", "man_track*.tif"),
    "ST segmentation": ("{sequence}_ST/SEG", "man_seg*.tif"),
}
ANNOTATION_GROUPS = ("GT segmentation", "GT tracking", "ST segmentation")


def file_indices(path: Path) -> tuple[int, ...]:
    """Return all numeric indices encoded in a CTC file name."""
    return tuple(int(value) for value in INDEX_VALUES.findall(path.stem))


def is_slice_annotation(path: Path) -> bool:
    """Return whether a file is a 3D gold z-slice, such as ``man_seg_001_007``."""
    return (
        path.stem.startswith("man_seg_")
        and len(file_indices(path)) == SLICE_SEGMENTATION_INDEX_COUNT
    )


def frame_number(path: Path) -> int:
    """Return the time index encoded in a CTC TIFF file name.

    Args:
        path: A raw, tracking or segmentation TIFF path.

    Returns:
        The time index; for 3D gold z-slices this is the first index.

    Raises:
        ValueError: If the name has no number.
    """
    indices = file_indices(path)
    if not indices:
        raise ValueError(f"No frame number found in {path.name}")
    return indices[0] if is_slice_annotation(path) else indices[-1]


def matching_files(directory: Path, pattern: str) -> list[Path]:
    """Return files matching a CTC name pattern, in numeric order."""
    if not directory.is_dir():
        return []
    return sorted(directory.glob(pattern), key=file_indices)


def frame_range(files: list[Path]) -> str | None:
    """Return a compact first-to-last file-name range."""
    if not files:
        return None
    if len(files) == 1:
        return files[0].name
    return f"{files[0].name} to {files[-1].name}"


def tiff_metadata(path: Path) -> tuple[tuple[int, ...], str, int]:
    """Read shape, dtype and page count without loading the TIFF array."""
    with TiffFile(path) as tiff_file:
        series = tiff_file.series[0]
        return tuple(series.shape), str(series.dtype), len(tiff_file.pages)


def directory_table(
    ctc_root: Path, datasets: dict[str, int], sequences: tuple[str, ...]
) -> pd.DataFrame:
    """Show which of the standard CTC folders exist for each sequence.

    Args:
        ctc_root: Folder that contains one folder per dataset.
        datasets: Dataset names mapped to their expected raw dimensions.
        sequences: Sequence names, usually ``("01", "02")``.

    Returns:
        One row per dataset and sequence with a True/False column per folder.
    """
    folders = {
        "raw": "{s}",
        "GT/SEG": "{s}_GT/SEG",
        "GT/TRA": "{s}_GT/TRA",
        "ST/SEG": "{s}_ST/SEG",
        "ERR_SEG": "{s}_ERR_SEG",
    }
    rows = []
    for dataset in datasets:
        root = ctc_root / dataset
        for sequence in sequences:
            row = {
                "dataset": dataset,
                "sequence": sequence,
                "dataset root": root.is_dir(),
            }
            for name, template in folders.items():
                row[name] = (root / template.format(s=sequence)).is_dir()
            rows.append(row)
    return pd.DataFrame(rows)


def collect_files(
    ctc_root: Path, datasets: dict[str, int], sequences: tuple[str, ...]
) -> dict[tuple[str, str, str], list[Path]]:
    """List the files of every file group for every dataset and sequence.

    Args:
        ctc_root: Folder that contains one folder per dataset.
        datasets: Dataset names mapped to their expected raw dimensions.
        sequences: Sequence names.

    Returns:
        Files keyed by ``(dataset, sequence, file group)``.
    """
    group_files = {}
    for dataset in datasets:
        for sequence in sequences:
            for group, (folder_template, pattern) in FILE_GROUPS.items():
                folder = ctc_root / dataset / folder_template.format(sequence=sequence)
                group_files[(dataset, sequence, group)] = matching_files(
                    folder, pattern
                )
    return group_files


def file_count_table(
    group_files: dict[tuple[str, str, str], list[Path]],
) -> pd.DataFrame:
    """Count files and show the file-name range of every file group.

    Args:
        group_files: Output of :func:`collect_files`.

    Returns:
        One row per dataset, sequence and file group.
    """
    rows = [
        {
            "dataset": dataset,
            "sequence": sequence,
            "file group": group,
            "count": len(files),
            "file range": frame_range(files),
        }
        for (dataset, sequence, group), files in group_files.items()
    ]
    return pd.DataFrame(rows)


def metadata_table(
    datasets: dict[str, int], group_files: dict[tuple[str, str, str], list[Path]]
) -> pd.DataFrame:
    """Read the first TIFF of each group and compare its shape with the raw data.

    3D gold z-slices are compared with the last two raw dimensions; everything
    else with the full raw shape.

    Args:
        datasets: Dataset names mapped to their expected raw dimensions.
        group_files: Output of :func:`collect_files`.

    Returns:
        One row per dataset, sequence and non-empty file group.
    """
    rows = []
    for (dataset, sequence, group), files in group_files.items():
        if not files:
            continue
        raw_files = group_files[(dataset, sequence, "raw")]
        raw_shape = tiff_metadata(raw_files[0])[0] if raw_files else None
        shape, dtype, page_count = tiff_metadata(files[0])
        expected_shape = raw_shape
        if raw_shape and group == "GT segmentation" and is_slice_annotation(files[0]):
            expected_shape = raw_shape[-2:]
        rows.append(
            {
                "dataset": dataset,
                "sequence": sequence,
                "file group": group,
                "sample file": files[0].name,
                "shape": shape,
                "dtype": dtype,
                "TIFF pages": page_count,
                "shape matches expected raw plane/volume": shape == expected_shape,
                "expected raw dimensions": (
                    len(shape) == datasets[dataset] if group == "raw" else None
                ),
            }
        )
    return pd.DataFrame(rows)


def annotation_coverage_table(
    group_files: dict[tuple[str, str, str], list[Path]],
) -> pd.DataFrame:
    """Check that every annotation belongs to an existing raw frame.

    Args:
        group_files: Output of :func:`collect_files`.

    Returns:
        One row per dataset, sequence and annotation group, listing any
        annotated frame numbers that have no raw frame.
    """
    rows = []
    for (dataset, sequence, group), files in group_files.items():
        if group not in ANNOTATION_GROUPS:
            continue
        raw_files = group_files[(dataset, sequence, "raw")]
        raw_numbers = {frame_number(path) for path in raw_files}
        annotation_numbers = {frame_number(path) for path in files}
        rows.append(
            {
                "dataset": dataset,
                "sequence": sequence,
                "annotation": group,
                "annotated frames": len(annotation_numbers),
                "annotations without raw frame": sorted(
                    annotation_numbers - raw_numbers
                ),
                "count": len(files),
            }
        )
    return pd.DataFrame(rows)


def lineage_table(
    ctc_root: Path, datasets: dict[str, int], sequences: tuple[str, ...]
) -> pd.DataFrame:
    """Check that each ``man_track.txt`` exists and has four fields per row.

    Args:
        ctc_root: Folder that contains one folder per dataset.
        datasets: Dataset names mapped to their expected raw dimensions.
        sequences: Sequence names.

    Returns:
        One row per dataset and sequence with the record count and first record.
    """
    rows = []
    for dataset in datasets:
        for sequence in sequences:
            path = ctc_root / dataset / f"{sequence}_GT/TRA/man_track.txt"
            lines = []
            if path.is_file():
                lines = [line.strip() for line in path.read_text().splitlines()]
                lines = [line for line in lines if line]
            rows.append(
                {
                    "dataset": dataset,
                    "sequence": sequence,
                    "lineage file exists": path.is_file(),
                    "lineage records": len(lines),
                    "four fields per row": (
                        all(len(line.split()) == LINEAGE_FIELD_COUNT for line in lines)
                        if lines
                        else None
                    ),
                    "first record": lines[0] if lines else None,
                }
            )
    return pd.DataFrame(rows)
