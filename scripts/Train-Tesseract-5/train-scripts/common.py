"""Shared helpers for the Tesseract training-data scripts."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from pathlib import Path

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")

# `<path><whitespace><text>`: accepts tab-separated rows (train_test.py) and space-separated ones.
_ENTRY_RE = re.compile(r"(\S+)(?:\s(.*))?")


def read_entries(path: Path) -> Iterator[tuple[int, str, str]]:
    """Yield (line_number, path, text) for every non-blank row of an annotation file. Text may be empty."""
    with path.open(encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.rstrip("\r\n")
            if not line.strip():
                continue
            match = _ENTRY_RE.match(line.lstrip())
            yield lineno, match.group(1), (match.group(2) or "").strip()


def natural_sort_key(path: Path) -> list[int | str]:
    """Sort key that orders 2_book before 10_book."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", path.name)]


def list_images(folder: Path) -> list[Path]:
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
    return sorted(files, key=natural_sort_key)


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
