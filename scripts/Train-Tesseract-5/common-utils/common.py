"""Shared helpers for the Tesseract evaluation scripts."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from pathlib import Path

log = logging.getLogger(__name__)

# `<path><whitespace><text>`: accepts both the tab-separated files written by
# train_test.py and the space-separated files used by the utils/ notebooks.
_ENTRY_RE = re.compile(r"(\S+)(?:\s(.*))?")


def split_entry(line: str) -> tuple[str, str] | None:
    """Split an annotation row into (path, text); None for a blank row. Text may be empty."""
    line = line.rstrip("\r\n")
    if not line.strip():
        return None
    match = _ENTRY_RE.match(line.lstrip())
    return match.group(1), (match.group(2) or "").strip()


def read_entries(path: Path) -> Iterator[tuple[int, str, str]]:
    """Yield (line_number, path, text) for every non-blank row of an annotation file."""
    with path.open(encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            entry = split_entry(line)
            if entry is not None:
                yield lineno, *entry


def natural_sort_key(path: Path) -> list[int | str]:
    """Sort key that orders 2_book before 10_book."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", path.name)]


def stem(path: str) -> str:
    """'line_images/12_book.jpg' -> '12_book'."""
    return Path(path).stem


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
