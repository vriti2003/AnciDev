#!/usr/bin/env python3
"""Flatten synthetic images from per-font subfolders into one folder.

`<source>/<font>/<file>` is copied to `<output>/<font>_<file>`, so files with
the same name in different font folders don't collide. Hidden files are skipped.

Example:
    python STEP_0A_arrange_syn_images.py ../images -o ../syn_images
"""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
from pathlib import Path

from common import setup_logging

log = logging.getLogger(__name__)


def flatten(source: Path, output: Path, separator: str) -> tuple[int, int]:
    """Copy every file one level below `source` into `output`; return (copied, failed)."""
    output.mkdir(parents=True, exist_ok=True)
    copied = failed = 0
    for subfolder in sorted(p for p in source.iterdir() if p.is_dir() and not p.name.startswith(".")):
        files = sorted(p for p in subfolder.iterdir() if p.is_file() and not p.name.startswith("."))
        for path in files:
            dest = output / f"{subfolder.name}{separator}{path.name}"
            try:
                shutil.copy2(path, dest)
                copied += 1
                log.debug("%s -> %s", path, dest.name)
            except OSError as exc:
                failed += 1
                log.error("Failed to copy %s: %s", path, exc)
        log.info("%s: %d files", subfolder.name, len(files))
    return copied, failed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, nargs="?", default=Path("../images"), help="Default: ../images")
    parser.add_argument("-o", "--output", type=Path, default=Path("../syn_images"), help="Default: ../syn_images")
    parser.add_argument("--separator", default="_", help="Joins folder and file name (default: _)")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if not args.source.is_dir():
        log.error("Source folder not found: %s", args.source.resolve())
        return 1
    copied, failed = flatten(args.source, args.output, args.separator)
    log.info("Copied %d files to %s", copied, args.output)
    if copied == 0:
        log.error("No files found in subfolders of %s", args.source)
    return 1 if failed or copied == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
