#!/usr/bin/env python3
"""Copy the images listed in a split file (train.txt / val.txt) into one folder and rewrite the list.

Each row is `<image path><whitespace><text>`. Image paths are resolved relative
to --root (default: the split file's folder). Every image found is copied to
the destination folder, and a refined list of `<new path>\\t<text>` rows is written.

Example:
    python STEP_0C_arrange_images_texts.py train.txt -d train_images -o train_refined.txt
    python STEP_0C_arrange_images_texts.py val.txt   -d val_images   -o val_refined.txt
"""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
from pathlib import Path

from common import read_entries, setup_logging

log = logging.getLogger(__name__)


def arrange(split_file: Path, root: Path, dest: Path, refined: Path) -> tuple[int, int]:
    """Copy images and write the refined list; return (copied, problems)."""
    dest.mkdir(parents=True, exist_ok=True)
    refined.parent.mkdir(parents=True, exist_ok=True)
    copied = problems = 0
    seen: dict[str, Path] = {}
    with refined.open("w", encoding="utf-8") as out:
        for lineno, image, text in read_entries(split_file):
            if not text:
                log.warning("%s:%d: no text for %s; skipping", split_file, lineno, image)
                problems += 1
                continue
            source = Path(image) if Path(image).is_absolute() else root / image
            if not source.is_file():
                log.warning("%s:%d: image not found: %s", split_file, lineno, source)
                problems += 1
                continue
            if seen.get(source.name, source) != source:
                log.warning("%s:%d: %s clashes with %s; skipping", split_file, lineno, source, seen[source.name])
                problems += 1
                continue
            seen[source.name] = source

            new_path = dest / source.name
            shutil.copy2(source, new_path)
            out.write(f"{new_path.as_posix()}\t{text}\n")
            copied += 1
    return copied, problems


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("split_file", type=Path, help="train.txt or val.txt")
    parser.add_argument("-d", "--dest", type=Path, required=True, help="Folder to copy images into, e.g. val_images")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Refined list to write, e.g. val_refined.txt")
    parser.add_argument("--root", type=Path, help="Base folder for relative image paths (default: split file's folder)")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if not args.split_file.is_file():
        log.error("Split file not found: %s", args.split_file)
        return 1
    root = args.root or args.split_file.parent
    try:
        copied, problems = arrange(args.split_file, root, args.dest, args.output)
    except (OSError, UnicodeDecodeError) as exc:
        log.error("%s", exc)
        return 1
    log.info("Copied %d images to %s; refined list in %s", copied, args.dest, args.output)
    if problems:
        log.warning("%d rows skipped", problems)
    return 1 if problems or copied == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
