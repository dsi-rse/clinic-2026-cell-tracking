"""Split a TYX TIFF movie into one CTC-style frame per file, optionally cropped.

Writes ``t000.tif``, ``t001.tif``, ... into the output folder, numbered by the
original frame number, which is the raw-input layout the tracking scripts read.

Example, reproducing the CLS loose-colony annotation crop (frames 0-19, the
1024 x 1024 region whose top-left corner is x=2048, y=320):

    python scripts/annotation/crop_2d_movie.py \
        --movie external/data/cls_raw/MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif \
        --output-dir external/data/cropped_movies_frame0_19/runner_input \
        --frames 0 20 --crop 2048 320 1024 1024
"""

import argparse
from pathlib import Path

import numpy as np
import tifffile

EXPECTED_MOVIE_DIMENSIONS = 3


def parse_args() -> argparse.Namespace:
    """Parse the movie, output folder, frame range and optional crop."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--movie", type=Path, required=True, help="TIFF movie shaped (T, Y, X)."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="New or empty folder for the t###.tif frames.",
    )
    parser.add_argument(
        "--frames",
        type=int,
        nargs=2,
        metavar=("START", "STOP"),
        help="Frame range to keep, STOP exclusive. Default: every frame.",
    )
    parser.add_argument(
        "--crop",
        type=int,
        nargs=4,
        metavar=("X", "Y", "WIDTH", "HEIGHT"),
        help="Region to keep, by its top-left corner and size. Default: full frame.",
    )
    return parser.parse_args()


def crop_movie(
    movie: np.ndarray,
    frames: tuple[int, int] | None,
    crop: tuple[int, int, int, int] | None,
) -> tuple[np.ndarray, int]:
    """Select a frame range and region from a movie.

    Args:
        movie: Array shaped ``(T, Y, X)``.
        frames: ``(start, stop)`` with ``stop`` exclusive, or ``None`` for all.
        crop: ``(x, y, width, height)``, or ``None`` for the full frame.

    Returns:
        The selected frames and the number of the first one.

    Raises:
        ValueError: If the movie is not 3D or the selection falls outside it.
    """
    if movie.ndim != EXPECTED_MOVIE_DIMENSIONS:
        raise ValueError(f"Expected a movie shaped (T, Y, X), but found {movie.shape}.")
    start, stop = frames if frames is not None else (0, movie.shape[0])
    if not 0 <= start < stop <= movie.shape[0]:
        raise ValueError(
            f"Frame range {start}-{stop} is outside a movie of {movie.shape[0]} frames."
        )
    x, y, width, height = crop if crop is not None else (0, 0, *movie.shape[:0:-1])
    if x < 0 or y < 0 or y + height > movie.shape[1] or x + width > movie.shape[2]:
        raise ValueError("The requested crop extends outside the original image.")
    return movie[start:stop, y : y + height, x : x + width], start


def main() -> None:
    """Crop the movie and save one TIFF per frame."""
    args = parse_args()
    movie = tifffile.imread(args.movie)
    print(f"Original movie: shape={movie.shape}, dtype={movie.dtype}")
    cropped, first_frame = crop_movie(
        movie,
        tuple(args.frames) if args.frames else None,
        tuple(args.crop) if args.crop else None,
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    if list(args.output_dir.glob("t*.tif")):
        raise FileExistsError(
            f"{args.output_dir} already contains TIFF files. "
            "Use a new directory to avoid overwriting previous data."
        )

    for frame_number, image in enumerate(cropped, start=first_frame):
        tifffile.imwrite(args.output_dir / f"t{frame_number:03d}.tif", image)
    print(
        f"Finished: {len(cropped)} frames with shape {cropped.shape[1:]} "
        f"in {args.output_dir}"
    )


if __name__ == "__main__":
    main()
