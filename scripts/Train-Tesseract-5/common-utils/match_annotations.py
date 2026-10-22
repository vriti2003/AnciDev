#!/usr/bin/env python3
"""Pair OCR predictions with ground truth by image name, writing `<prediction>****<ground_truth>` rows.

Both inputs are `<path><whitespace><text>` files; rows are matched on the
path's stem, so `op_text_files/12_book.txt` pairs with `line_images/12_book.jpg`.
Output rows follow the ground-truth file's order.

Example:
    python match_annotations.py merged_annotations.txt val.txt -o matched_annotations.txt
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from common import read_entries, setup_logging, stem

log = logging.getLogger(__name__)

SEPARATOR = "****"


def load_predictions(path: Path) -> dict[str, str]:
    predictions: dict[str, str] = {}
    for lineno, file_path, text in read_entries(path):
        name = stem(file_path)
        if name in predictions:
            log.warning("%s:%d: duplicate prediction for %s; keeping the last one", path, lineno, name)
        predictions[name] = text
    return predictions


def match(predictions: dict[str, str], ground_truth: Path, output: Path, separator: str) -> tuple[int, list[str]]:
    """Write matched rows; return (matched_count, unmatched_names)."""
    matched = 0
    unmatched: list[str] = []
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as out:
        for lineno, file_path, text in read_entries(ground_truth):
            if not text:
                log.warning("%s:%d: no ground-truth text for %s; skipping", ground_truth, lineno, file_path)
                continue
            if separator in text:
                log.warning("%s:%d: ground truth contains %r; skipping", ground_truth, lineno, separator)
                continue
            name = stem(file_path)
            if name not in predictions:
                unmatched.append(name)
                continue
            out.write(f"{predictions[name]}{separator}{text}\n")
            matched += 1
    return matched, unmatched


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("predictions", type=Path, help="Merged OCR predictions (merged_annotations.txt)")
    parser.add_argument("ground_truth", type=Path, help="Ground-truth annotations (e.g. val.txt)")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("matched_annotations.txt"),
        help="Output file (default: matched_annotations.txt)",
    )
    parser.add_argument(
        "--separator", default=SEPARATOR, help=f"Prediction/ground-truth separator (default: {SEPARATOR})"
    )
    parser.add_argument("--unmatched", type=Path, help="Also write the unmatched image names to this file")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    for path in (args.predictions, args.ground_truth):
        if not path.is_file():
            log.error("File not found: %s", path)
            return 1

    try:
        predictions = load_predictions(args.predictions)
        log.info("Loaded %d predictions from %s", len(predictions), args.predictions)
        matched, unmatched = match(predictions, args.ground_truth, args.output, args.separator)
        if args.unmatched:
            args.unmatched.write_text("".join(f"{name}\n" for name in unmatched), encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        log.error("%s", exc)
        return 1

    log.info("Matched %d entries -> %s", matched, args.output)
    if unmatched:
        log.warning("%d ground-truth entries have no prediction, e.g. %s", len(unmatched), ", ".join(unmatched[:10]))
    if matched == 0:
        log.error("Nothing matched; check that both files use the same image names")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
