#!/usr/bin/env python3
"""Write one ground-truth file `<output>/<image stem>.txt` per row of a refined list.

Example:
    python STEP_1_prepare_ground_truth.py train_refined.txt -o train_texts
    python STEP_1_prepare_ground_truth.py val_refined.txt   -o val_texts
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from common import read_entries, setup_logging

log = logging.getLogger(__name__)


def split_text_by_image(list_file: Path, output_dir: Path) -> tuple[int, int]:
    """Return (written, skipped)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written = skipped = 0
    seen: dict[str, int] = {}
    for lineno, image, text in read_entries(list_file):
        if not text:
            log.warning("%s:%d: no text for %s; skipping", list_file, lineno, image)
            skipped += 1
            continue
        stem = Path(image).stem
        if stem in seen:
            log.warning("%s:%d: %s already written from line %d; overwriting", list_file, lineno, stem, seen[stem])
        seen[stem] = lineno
        (output_dir / f"{stem}.txt").write_text(text, encoding="utf-8")
        written += 1
    return written, skipped


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("list_file", type=Path, help="Refined list from STEP_0C, e.g. val_refined.txt")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Folder for .txt files, e.g. val_texts")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if not args.list_file.is_file():
        log.error("List file not found: %s", args.list_file)
        return 1
    try:
        written, skipped = split_text_by_image(args.list_file, args.output)
    except (OSError, UnicodeDecodeError) as exc:
        log.error("%s", exc)
        return 1
    log.info("Wrote %d ground-truth files to %s", written, args.output)
    if skipped:
        log.warning("%d rows skipped", skipped)
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main())
