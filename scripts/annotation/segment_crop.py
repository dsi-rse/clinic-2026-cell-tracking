"""Crop a 2D time-lapse movie and segment every frame with Cellpose 4.

Writes the cropped raw movie (``crop_raw.tif``) and one instance-label stack
(``pred_seg.tif``) to the output folder, plus ``crop.json`` recording the crop,
frames and Cellpose settings. These are the inputs for the Ultrack sweep and
for hand-correcting a ground truth.

Run from the repository root in the Cellpose 4 environment described in
``scripts/ultrack/README.md``:

    PYTHONPATH=src python scripts/annotation/segment_crop.py \
        --movie <AMANDA_DATA_ROOT>/MAX_ch1_z3_10_Loose_colonies_H2B_T_17HRSto24HRS_20minintervals-2-2.tif \
        --output-dir <RUN_ROOT>/gardel-loose-colony \
        --crop 1586 2535 197 1262 --drop-last-frames 1 --diameter 65 --gpu
"""

import argparse
import json
from pathlib import Path

import numpy as np
import tifffile


def parse_args() -> argparse.Namespace:
    """Read the command-line arguments.

    Returns:
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--movie", type=Path, required=True, help="2D time-lapse TIFF (T, Y, X)."
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--crop",
        type=int,
        nargs=4,
        required=True,
        metavar=("Y0", "Y1", "X0", "X1"),
        help="Crop rows Y0:Y1 and columns X0:X1, in pixels.",
    )
    parser.add_argument(
        "--drop-last-frames",
        type=int,
        default=0,
        help="Number of frames to leave out at the end of the movie.",
    )
    parser.add_argument(
        "--diameter", type=float, required=True, help="Nucleus diameter in pixels."
    )
    parser.add_argument(
        "--gpu", action="store_true", help="Use a GPU if Cellpose finds one."
    )
    return parser.parse_args()


def crop_movie(movie: np.ndarray, crop: list[int], drop_last_frames: int) -> np.ndarray:
    """Cut a rectangle out of every frame and drop frames at the end.

    Args:
        movie: Time-lapse array shaped (T, Y, X).
        crop: ``[y0, y1, x0, x1]`` in pixels.
        drop_last_frames: Number of frames to leave out at the end.

    Returns:
        The cropped movie shaped (T - drop_last_frames, y1 - y0, x1 - x0).

    Raises:
        ValueError: If the movie is not 3D or the crop lies outside it.
    """
    if movie.ndim != 3:  # noqa: PLR2004 - (T, Y, X)
        raise ValueError(f"Expected a movie shaped (T, Y, X), got {movie.shape}.")
    y0, y1, x0, x1 = crop
    _, height, width = movie.shape
    if not (0 <= y0 < y1 <= height and 0 <= x0 < x1 <= width):
        raise ValueError(f"Crop {crop} lies outside the movie of shape {movie.shape}.")
    last_frame = movie.shape[0] - drop_last_frames
    return movie[:last_frame, y0:y1, x0:x1]


def segment_frames(crop: np.ndarray, diameter: float, use_gpu: bool) -> np.ndarray:
    """Segment every frame with the default Cellpose 4 model.

    Args:
        crop: Cropped movie shaped (T, Y, X).
        diameter: Nucleus diameter in pixels.
        use_gpu: Whether to ask Cellpose for a GPU.

    Returns:
        Instance labels shaped like ``crop``, as 16-bit integers.
    """
    from cellpose import models

    model = models.CellposeModel(gpu=use_gpu)
    labels = []
    for index, frame in enumerate(crop):
        frame_labels = model.eval(frame, diameter=diameter)[0]
        print(f"frame {index}: {int(frame_labels.max())} nuclei", flush=True)
        labels.append(frame_labels)
    return np.stack(labels).astype(np.uint16)


def main() -> None:
    """Crop the movie, segment it and save the results."""
    args = parse_args()
    if not args.movie.is_file():
        raise FileNotFoundError(f"Movie does not exist: {args.movie}")

    crop = crop_movie(tifffile.imread(args.movie), args.crop, args.drop_last_frames)
    labels = segment_frames(crop, args.diameter, args.gpu)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(args.output_dir / "crop_raw.tif", crop)
    tifffile.imwrite(args.output_dir / "pred_seg.tif", labels)
    record = {
        "movie": args.movie.name,
        "crop_y0_y1_x0_x1": args.crop,
        "dropped_last_frames": args.drop_last_frames,
        "crop_shape": list(crop.shape),
        "cellpose_model": "CellposeModel default (Cellpose 4)",
        "diameter": args.diameter,
        "nuclei_per_frame": [int(frame.max()) for frame in labels],
    }
    (args.output_dir / "crop.json").write_text(json.dumps(record, indent=2))
    print(f"Saved crop_raw.tif, pred_seg.tif and crop.json to {args.output_dir}")


if __name__ == "__main__":
    main()
