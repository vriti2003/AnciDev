#!/usr/bin/env python3
"""Build train.txt and val.txt from every */line_images/annotations.txt under a dataset root.

Each output row is `<prefix><image>\\t<text>`. Rows that line_level_images.py
could not pair ([NO_TEXT] / [NO_IMAGE]) are skipped unless --keep-unmatched is set.

Example:
    python train_test.py ../manuscript_dataset/Archive_Org -o . --train-ratio 0.8 --seed 42
"""

from __future__ import annotations

import argparse
import logging
import random
import sys
from pathlib import Path

log = logging.getLogger(__name__)

ANNOTATION_GLOB = "line_images/annotations.txt"
UNMATCHED_MARKERS = ("[NO_TEXT]", "[NO_IMAGE]")


def find_annotation_files(base: Path) -> list[Path]:
    # Sorted so the seeded shuffle gives the same split on every machine.
    return sorted(base.rglob(ANNOTATION_GLOB))


def collect_entries(annotation_files: list[Path], keep_unmatched: bool) -> list[str]:
    entries: list[str] = []
    skipped = 0
    for path in annotation_files:
        log.info("Reading %s", path)
        with path.open(encoding="utf-8") as f:
            for lineno, raw in enumerate(f, 1):
                line = raw.strip()
                if not line:
                    continue
                image, sep, text = line.partition("\t")
                if not sep or not image or not text:
                    log.warning("%s:%d: malformed row, skipping: %r", path, lineno, line)
                    skipped += 1
                    continue
                if not keep_unmatched and (image in UNMATCHED_MARKERS or text in UNMATCHED_MARKERS):
                    skipped += 1
                    continue
                entries.append(line)
    if skipped:
        log.info("Skipped %d unmatched or malformed rows", skipped)
    return entries


def split_entries(entries: list[str], train_ratio: float, seed: int) -> tuple[list[str], list[str]]:
    shuffled = entries.copy()
    random.Random(seed).shuffle(shuffled)
    split = int(len(shuffled) * train_ratio)
    return shuffled[:split], shuffled[split:]


def write_split(path: Path, entries: list[str], prefix: str) -> None:
    with path.open("w", encoding="utf-8") as f:
        f.writelines(f"{prefix}{entry}\n" for entry in entries)
    log.info("Wrote %s (%d rows)", path, len(entries))


def ratio(value: str) -> float:
    r = float(value)
    if not 0 < r < 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1 (exclusive)")
    return r


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base", type=Path, help="Dataset root to search for */line_images/annotations.txt")
    parser.add_argument("-o", "--output", type=Path, default=Path("."), help="Output folder (default: .)")
    parser.add_argument("--train-ratio", type=ratio, default=0.8, help="Fraction for training (default: 0.8)")
    parser.add_argument("--seed", type=int, default=42, help="Shuffle seed (default: 42)")
    parser.add_argument("--prefix", default="line_images/", help="Prefix for image paths (default: line_images/)")
    parser.add_argument("--keep-unmatched", action="store_true", help="Keep [NO_TEXT]/[NO_IMAGE] rows")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    if not args.base.is_dir():
        log.error("Dataset root does not exist: %s", args.base.resolve())
        return 1

    annotation_files = find_annotation_files(args.base)
    if not annotation_files:
        log.error("No %s files found under %s", ANNOTATION_GLOB, args.base)
        return 1
    log.info("Found %d annotation files", len(annotation_files))

    try:
        entries = collect_entries(annotation_files, args.keep_unmatched)
    except (OSError, UnicodeDecodeError) as exc:
        log.error("Could not read annotations: %s", exc)
        return 1
    if not entries:
        log.error("No usable entries found")
        return 1

    train, val = split_entries(entries, args.train_ratio, args.seed)
    log.info("Total %d: train %d, val %d", len(entries), len(train), len(val))

    args.output.mkdir(parents=True, exist_ok=True)
    write_split(args.output / "train.txt", train, args.prefix)
    write_split(args.output / "val.txt", val, args.prefix)
    return 0


if __name__ == "__main__":
    sys.exit(main())
