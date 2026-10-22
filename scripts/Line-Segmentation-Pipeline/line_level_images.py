#!/usr/bin/env python3
"""Segment page images into line images and pair each line with its ground-truth text.

For every page image `<page>.<ext>` the matching text file `<text-folder>/<page>.txt`
is read (one line of text per line of the page). Line images are written as
`<n>_<book>.jpg` (n counts up across all pages), and `annotations.txt` in the
output folder gets one tab-separated `<image>\\t<text>` row per line. Unmatched
lines are written as `<image>\\t[NO_TEXT]` or `[NO_IMAGE]\\t<text>`.

Example:
    python line_level_images.py \\
        --images ../manuscript_dataset/<book>/page_level/images \\
        --text ../manuscript_dataset/<book>/line_level/text \\
        --output ../manuscript_dataset/<book>/line_level/line_images \\
        --book <book>
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

import cv2
import numpy as np

from image_utils import binarize, list_images, load_grayscale, save_image, setup_logging

log = logging.getLogger(__name__)

NO_TEXT = "[NO_TEXT]"
NO_IMAGE = "[NO_IMAGE]"


@dataclass(frozen=True)
class SegmentationParams:
    peak_ratio: float = 0.2  # a row is text if its ink exceeds this fraction of the densest row...
    mean_ratio: float = 0.5  # ...or this fraction of the mean of non-empty rows, whichever is larger
    padding: int = 5
    min_height: int = 10
    min_width: int = 20


def find_line_boundaries(binary: np.ndarray, params: SegmentationParams) -> list[tuple[int, int]]:
    """Find (start_row, end_row) of text lines from the horizontal ink projection."""
    projection = np.count_nonzero(binary == 0, axis=1)
    max_projection = projection.max()
    if max_projection == 0:
        return []
    mean_projection = projection[projection > 0].mean()
    threshold = max(max_projection * params.peak_ratio, mean_projection * params.mean_ratio)

    boundaries = []
    start = None
    for row, value in enumerate(projection):
        if value > threshold and start is None:
            start = row
        elif value <= threshold and start is not None:
            boundaries.append((start, row))
            start = None
    if start is not None:
        boundaries.append((start, len(projection)))
    return boundaries


def crop_line(binary: np.ndarray, start: int, end: int, params: SegmentationParams) -> np.ndarray | None:
    """Cut a padded line strip and trim blank columns; None if it is too small to be text."""
    strip = binary[max(0, start - params.padding) : min(binary.shape[0], end + params.padding), :]
    ink_cols = np.flatnonzero(np.count_nonzero(strip == 0, axis=0))
    if ink_cols.size == 0:
        return None
    line = strip[:, ink_cols[0] : ink_cols[-1] + 1]
    if line.shape[0] < params.min_height or line.shape[1] < params.min_width:
        return None
    return line


def read_text_lines(path: Path) -> list[str]:
    if not path.exists():
        log.warning("No matching text file: %s", path)
        return []
    with path.open(encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def process_page(
    image_path: Path,
    text_path: Path,
    output_folder: Path,
    book: str,
    line_counter: int,
    anno: TextIO,
    params: SegmentationParams,
) -> int:
    """Extract lines from one page, write them and their annotations; return the next line number."""
    gray = load_grayscale(image_path)
    binary, threshold = binarize(gray, high_cap=200, mid_cap=180, low_floor=100)
    log.debug("%s: binarization threshold %s", image_path.name, threshold)

    text_lines = read_text_lines(text_path)
    lines = [
        line
        for start, end in find_line_boundaries(binary, params)
        if (line := crop_line(binary, start, end, params)) is not None
    ]

    for idx, line in enumerate(lines):
        name = f"{line_counter}_{book}.jpg"
        save_image(line, output_folder / name)
        anno.write(f"{name}\t{text_lines[idx] if idx < len(text_lines) else NO_TEXT}\n")
        line_counter += 1
    for text in text_lines[len(lines) :]:
        anno.write(f"{NO_IMAGE}\t{text}\n")

    if len(lines) != len(text_lines):
        log.warning("%s: %d line images vs %d text lines", image_path.name, len(lines), len(text_lines))
    log.info("%s: extracted %d lines", image_path.name, len(lines))
    return line_counter


def process_folder(
    image_folder: Path,
    text_folder: Path,
    output_folder: Path,
    book: str,
    anno_filename: str,
    params: SegmentationParams,
    start_index: int = 1,
) -> int:
    images = list_images(image_folder)
    if not images:
        log.error("No images found in %s", image_folder)
        return 1

    output_folder.mkdir(parents=True, exist_ok=True)
    if any(output_folder.glob(f"*_{book}.jpg")):
        log.warning("%s already contains line images for %s; they will be overwritten", output_folder, book)

    anno_path = output_folder / anno_filename
    log.info("Found %d page images", len(images))
    failures = 0
    line_counter = start_index
    with anno_path.open("w", encoding="utf-8") as anno:
        for i, image_path in enumerate(images, 1):
            log.info("[%d/%d] %s", i, len(images), image_path.name)
            try:
                line_counter = process_page(
                    image_path, text_folder / f"{image_path.stem}.txt", output_folder, book, line_counter, anno, params
                )
            except (OSError, ValueError, cv2.error) as exc:
                failures += 1
                log.error("Failed on %s: %s", image_path.name, exc)

    log.info("Done: %d line images, annotations in %s", line_counter - start_index, anno_path)
    if failures:
        log.error("%d page(s) failed", failures)
    return 1 if failures else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--images", type=Path, required=True, help="Folder of page images")
    parser.add_argument("--text", type=Path, required=True, help="Folder of <page>.txt ground-truth files")
    parser.add_argument("--output", type=Path, required=True, help="Folder for line images and annotations")
    parser.add_argument("--book", required=True, help="Book name used in line image filenames")
    parser.add_argument("--annotations", default="annotations.txt", help="Annotations filename (default: %(default)s)")
    parser.add_argument("--start-index", type=positive_int, default=1, help="First line image number (default: 1)")

    defaults = SegmentationParams()
    seg = parser.add_argument_group("segmentation tuning")
    seg.add_argument(
        "--peak-ratio",
        type=float,
        default=defaults.peak_ratio,
        help="Row is text if ink > this fraction of the densest row (default: %(default)s)",
    )
    seg.add_argument(
        "--mean-ratio",
        type=float,
        default=defaults.mean_ratio,
        help="...or > this fraction of the mean non-empty row, whichever is larger (default: %(default)s)",
    )
    seg.add_argument(
        "--padding",
        type=int,
        default=defaults.padding,
        help="Rows of padding above/below each line (default: %(default)s)",
    )
    seg.add_argument(
        "--min-height",
        type=int,
        default=defaults.min_height,
        help="Drop lines shorter than this (default: %(default)s px)",
    )
    seg.add_argument(
        "--min-width",
        type=int,
        default=defaults.min_width,
        help="Drop lines narrower than this (default: %(default)s px)",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def positive_int(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return n


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    for folder in (args.images, args.text):
        if not folder.is_dir():
            log.error("Folder does not exist: %s", folder)
            return 1
    params = SegmentationParams(args.peak_ratio, args.mean_ratio, args.padding, args.min_height, args.min_width)
    return process_folder(args.images, args.text, args.output, args.book, args.annotations, params, args.start_index)


if __name__ == "__main__":
    sys.exit(main())
