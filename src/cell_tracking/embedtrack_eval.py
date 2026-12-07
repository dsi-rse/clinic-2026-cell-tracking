"""Run pretrained EmbedTrack models on CTC training sequences and score them.

Used by ``notebooks/embedtrack/embedtrack_pretrained_eval.ipynb``. The EmbedTrack
code is imported inside the functions, so this module can be imported (and
linted) in environments that do not have EmbedTrack installed.
"""

import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
import tifffile

REPO_ROOT = Path(__file__).resolve().parents[2]
EMBEDTRACK_DIR = REPO_ROOT / "external" / "EmbedTrack"
RAW_DIR = EMBEDTRACK_DIR / "ctc_raw_data" / "train"
MODEL_DIR = EMBEDTRACK_DIR / "KIT-Loe-GE" / "models"
RESULTS_DIR = EMBEDTRACK_DIR / "results"
SCORING_TOOLS_DIR = EMBEDTRACK_DIR / "embedtrack" / "ctc_metrics" / "CTC_eval"

# Table 1 of Loeffler & Mikut (challenge sequences). OP_CTB = (SEG + TRA) / 2.
PUBLISHED_SCORES = {
    "Fluo-N2DH-GOWT1": {"SEG": 0.929, "TRA": 0.951, "OP_CTB": 0.940},
    "Fluo-N2DL-HeLa": {"SEG": 0.906, "TRA": 0.992, "OP_CTB": 0.949},
}

PREVIEW_FIGURE_SIZE = (12, 6)
PREVIEW_DPI = 120
PREVIEW_ALPHA = 0.6
PREVIEW_COLOR_COUNT = 20


def require_gpu() -> None:
    """Stop early if no GPU is visible, since inference is too slow on CPU.

    Raises:
        RuntimeError: If PyTorch cannot see a CUDA GPU.
    """
    import torch

    print("CUDA available:", torch.cuda.is_available())
    if not torch.cuda.is_available():
        raise RuntimeError("No GPU found. Run this inside a Slurm GPU job.")


def result_dir(data_set: str, sequence: str, run_tag: str) -> Path:
    """Return the folder that holds one sequence's CTC result.

    Args:
        data_set: CTC dataset name, such as ``"Fluo-N2DL-HeLa"``.
        sequence: Sequence number, such as ``"01"``.
        run_tag: Name of the model set, such as ``"KIT-Loe-GE"``.

    Returns:
        The ``<sequence>_RES`` folder inside ``RESULTS_DIR``.
    """
    return RESULTS_DIR / data_set / run_tag / "train" / f"{sequence}_RES"


def check_inputs(data_sets: list[str], sequences: list[str]) -> None:
    """Check that the raw data, ground truth, models and scoring tools exist.

    Args:
        data_sets: CTC dataset names to run.
        sequences: Sequence numbers to run, such as ``["01", "02"]``.

    Raises:
        FileNotFoundError: Listing every missing input, if any are missing.
    """
    required = [SCORING_TOOLS_DIR]
    for data_set in data_sets:
        for sequence in sequences:
            required += [
                RAW_DIR / data_set / sequence,
                RAW_DIR / data_set / f"{sequence}_GT",
            ]
        required += [
            MODEL_DIR / data_set / "best_iou_model.pth",
            MODEL_DIR / data_set / "config.json",
        ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing inputs:\n" + "\n".join(missing))
    print("All inputs found.")


def run_inference_and_score(
    data_sets: list[str],
    sequences: list[str],
    batch_size: int,
    run_tag: str,
    score: bool,
) -> dict[str, dict]:
    """Run the pretrained model on each sequence and score the result.

    A sequence whose result folder already exists is not run again, so this
    can be re-run safely. EmbedTrack writes ``<sequence>_RES`` next to the raw
    data; it is moved into ``RESULTS_DIR`` before scoring, so a crash while
    scoring never leaves results half-moved.

    Args:
        data_sets: CTC dataset names to run.
        sequences: Sequence numbers to run.
        batch_size: Inference batch size.
        run_tag: Name of the model set, used in the result paths.
        score: Whether to score with the official CTC programs. Set False on
            nodes where those programs crash; results are still saved.

    Returns:
        A dict mapping ``"<dataset>/<sequence>"`` to its CTC scores. Empty if
        ``score`` is False.
    """
    from embedtrack.ctc_metrics.eval_ctc import calc_ctc_scores
    from embedtrack.infer.infer_ctc_data import inference

    scores = {}
    for data_set in data_sets:
        model_path = MODEL_DIR / data_set / "best_iou_model.pth"
        config_path = MODEL_DIR / data_set / "config.json"
        for sequence in sequences:
            image_dir = RAW_DIR / data_set / sequence
            output_dir = result_dir(data_set, sequence, run_tag)
            if output_dir.exists():
                print("Reusing existing results:", output_dir)
            else:
                start = time.time()
                inference(
                    str(image_dir),
                    str(model_path),
                    str(config_path),
                    batch_size=batch_size,
                )
                print(
                    f"{data_set} {sequence}: inference took {time.time() - start:.0f} s"
                )
                output_dir.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(f"{image_dir}_RES", output_dir)
            if score:
                ground_truth_dir = RAW_DIR / data_set / f"{sequence}_GT"
                scores[f"{data_set}/{sequence}"] = calc_ctc_scores(
                    output_dir, ground_truth_dir
                )
            else:
                print(
                    f"{data_set} {sequence}: scoring skipped; results kept at {output_dir}"
                )
    return scores


def save_scores(scores: dict[str, dict], run_tag: str) -> Path:
    """Save the scores as JSON in ``RESULTS_DIR``.

    Args:
        scores: Output of ``run_inference_and_score``.
        run_tag: Name of the model set, used in the file name.

    Returns:
        The path of the saved JSON file.
    """
    path = RESULTS_DIR / f"ctc_scores_{run_tag}_pretrained.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as score_file:
        json.dump(scores, score_file, indent=2, default=str)
    print("Saved", path)
    return path


def per_sequence_table(scores: dict[str, dict]) -> pd.DataFrame:
    """Put SEG, TRA and DET for every scored sequence in one table.

    Args:
        scores: Output of ``run_inference_and_score``.

    Returns:
        A table with one row per sequence.
    """
    rows = []
    for key, metrics in scores.items():
        data_set, sequence = key.split("/")
        rows.append(
            {
                "dataset": data_set,
                "sequence": sequence,
                **{name: metrics.get(name, np.nan) for name in ["SEG", "TRA", "DET"]},
            }
        )
    return pd.DataFrame(rows)


def compare_with_paper(
    scores: dict[str, dict], data_sets: list[str], sequences: list[str]
) -> pd.DataFrame:
    """Compare the mean scores over sequences with the published scores.

    The published scores come from the hidden challenge sequences; ours come
    from the training sequences, so ours are expected to be optimistic.

    Args:
        scores: Output of ``run_inference_and_score``.
        data_sets: CTC dataset names to compare.
        sequences: Sequence numbers to average over.

    Returns:
        A table with one row per dataset and metric. Datasets without scores
        for every sequence are left out.
    """
    rows = []
    for data_set in data_sets:
        keys = [f"{data_set}/{sequence}" for sequence in sequences]
        if not all(key in scores for key in keys):
            print(f"{data_set}: no scores to compare")
            continue
        seg = np.mean([scores[key]["SEG"] for key in keys])
        tra = np.mean([scores[key]["TRA"] for key in keys])
        ours = {"SEG": seg, "TRA": tra, "OP_CTB": (seg + tra) / 2}
        for metric, value in ours.items():
            published = PUBLISHED_SCORES[data_set][metric]
            rows.append(
                {
                    "dataset": data_set,
                    "metric": metric,
                    "paper": published,
                    "ours": value,
                    "difference": value - published,
                }
            )
    return pd.DataFrame(rows)


def save_previews(data_set: str, sequence: str, run_tag: str) -> list[Path]:
    """Save raw-versus-prediction images for the first, middle and last frame.

    Args:
        data_set: CTC dataset name.
        sequence: Sequence number.
        run_tag: Name of the model set, used in the result paths.

    Returns:
        The paths of the saved PNG files (empty if there are no masks).
    """
    import matplotlib.pyplot as plt

    output_dir = result_dir(data_set, sequence, run_tag)
    masks = sorted(output_dir.glob("mask*.tif"))
    if not masks:
        print("No masks found in", output_dir)
        return []

    saved = []
    for mask_path in {masks[0], masks[len(masks) // 2], masks[-1]}:
        frame = int(mask_path.stem.replace("mask", ""))
        image = tifffile.imread(RAW_DIR / data_set / sequence / f"t{frame:03d}.tif")
        labels = tifffile.imread(mask_path)
        figure, axes = plt.subplots(1, 2, figsize=PREVIEW_FIGURE_SIZE)
        axes[0].imshow(image, cmap="gray")
        axes[0].set_title(f"{data_set} seq {sequence} raw t{frame:03d}")
        axes[1].imshow(image, cmap="gray")
        colored = np.ma.masked_where(labels == 0, labels % PREVIEW_COLOR_COUNT)
        axes[1].imshow(
            colored, cmap="tab20", alpha=PREVIEW_ALPHA, interpolation="nearest"
        )
        axes[1].set_title(f"predicted labels ({len(np.unique(labels)) - 1} cells)")
        for axis in axes:
            axis.axis("off")
        png_path = output_dir.parent / f"preview_{sequence}_t{frame:03d}.png"
        figure.savefig(png_path, dpi=PREVIEW_DPI, bbox_inches="tight")
        plt.show()
        plt.close(figure)
        saved.append(png_path)
    print("Saved", *sorted(saved), sep="\n  ")
    return sorted(saved)
