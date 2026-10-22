#!/usr/bin/env python3
"""Normalise a folder tree of line images to grayscale JPEG.

- `.png` files are converted to grayscale, cropped to the bounding box of their
  dark (< 128) pixels and saved as `<name>.jpg` next to the original.
- Colour `.jpg` files are converted to grayscale in place; files that are
  already grayscale are left untouched to avoid re-compressing them.

Example:
    python png_to_jpg_converter.py line_images_copy --delete-png
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import cv2
import numpy as np

from image_utils import load_grayscale, save_image, setup_logging

log = logging.getLogger(__name__)

DARK_THRESHOLD = 128


def crop_to_ink(gray: np.ndarray, dark_threshold: int = DARK_THRESHOLD) -> np.ndarray:
    """Crop to the bounding box of dark pixels; return the image unchanged if there are none."""
    dark = gray < dark_threshold
    rows = np.flatnonzero(dark.any(axis=1))
    if rows.size == 0:
        return gray
    cols = np.flatnonzero(dark.any(axis=0))
    return gray[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1]


def convert_png(path: Path, delete_source: bool, dark_threshold: int = DARK_THRESHOLD) -> bool:
    """Convert one PNG to a cropped grayscale JPEG; return True if a file was written."""
    target = path.with_suffix(".jpg")
    if target.exists():
        log.warning("Skipping %s: %s already exists", path, target.name)
        return False
    gray = load_grayscale(path)
    if not (gray < dark_threshold).any():
        log.warning("%s has no dark pixels; saving without cropping", path)
    save_image(crop_to_ink(gray, dark_threshold), target)
    if delete_source:
        path.unlink()
    log.debug("%s -> %s", path, target.name)
    return True


def convert_jpg(path: Path) -> bool:
    """Convert a colour JPEG to grayscale in place; return True if it was rewritten."""
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"Could not read image: {path}")
    if img.ndim == 2:
        return False
    save_image(load_grayscale(path), path)
    log.debug("%s -> grayscale", path)
    return True


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("directory", type=Path, help="Root folder to process recursively")
    parser.add_argument("--delete-png", action="store_true", help="Delete each PNG after it is converted")
    parser.add_argument(
        "--dark-threshold",
        type=pixel_value,
        default=DARK_THRESHOLD,
        help="Pixels below this count as ink when cropping PNGs (default: %(default)s)",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def pixel_value(value: str) -> int:
    n = int(value)
    if not 0 <= n <= 255:
        raise argparse.ArgumentTypeError("must be between 0 and 255")
    return n


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if not args.directory.is_dir():
        log.error("Directory does not exist: %s", args.directory)
        return 1

    files = sorted(p for p in args.directory.rglob("*") if p.is_file() and p.suffix.lower() in {".png", ".jpg"})
    log.info("Found %d images under %s", len(files), args.directory)

    converted = failures = 0
    for path in files:
        try:
            if path.suffix.lower() == ".png":
                converted += convert_png(path, args.delete_png, args.dark_threshold)
            else:
                converted += convert_jpg(path)
        except (OSError, ValueError, cv2.error) as exc:
            failures += 1
            log.error("Failed on %s: %s", path, exc)

    log.info("Done: %d converted, %d unchanged, %d failed", converted, len(files) - converted - failures, failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
