"""Validate and evaluate one complete result sequence in CTC format."""

import argparse
from pathlib import Path

from cell_tracking.ctc_evaluation import build_published_reference, evaluate_and_report


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Validate a complete CTC result sequence and calculate DET, SEG, "
            "TRA, and OP_CTB with py-ctcmetrics."
        )
    )
    parser.add_argument(
        "--ground-truth-dir",
        type=Path,
        required=True,
        help="CTC ground-truth directory, such as Fluo-N2DL-HeLa/01_GT.",
    )
    parser.add_argument(
        "--result-dir",
        type=Path,
        required=True,
        help="Complete CTC result directory, such as 01_RES.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help=(
            "Directory for ctc_metrics.json and ctc_metrics.csv. The default "
            "is <result parent>/evaluation/<result name>."
        ),
    )
    parser.add_argument(
        "--dataset",
        default="unknown",
        help="Dataset name to record in the evaluation files.",
    )
    parser.add_argument(
        "--method",
        default="unknown",
        help="Method or experiment name to record in the evaluation files.",
    )
    parser.add_argument(
        "--num-workers",
        type=int,
        default=1,
        help="Number of py-ctcmetrics worker processes. Default: 1.",
    )
    parser.add_argument(
        "--published-seg",
        type=float,
        help="Optional published SEG value for comparison.",
    )
    parser.add_argument(
        "--published-tra",
        type=float,
        help="Optional published TRA value for comparison.",
    )
    parser.add_argument(
        "--published-ctb",
        type=float,
        help="Optional published CTB value for comparison.",
    )
    return parser.parse_args()


def main() -> None:
    """Run validation, evaluation, reporting, and result comparison."""
    args = parse_args()
    published = build_published_reference(
        args.published_seg, args.published_tra, args.published_ctb
    )
    evaluate_and_report(
        args.ground_truth_dir,
        args.result_dir,
        output_dir=args.output_dir,
        dataset=args.dataset,
        method=args.method,
        num_workers=args.num_workers,
        published=published,
    )


if __name__ == "__main__":
    main()
