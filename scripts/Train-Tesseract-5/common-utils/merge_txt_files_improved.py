#!/usr/bin/env python3
"""Merge per-image OCR output files (<image>.txt) into one `<file_path>\\t<prediction>` file.

By default the prediction is every non-blank line of the file joined with a
space, and a file with no text gives an empty prediction, so lines that OCR
missed still count as errors in the CER/WER. Use --second-line to reproduce
the original notebook, which took line 2 only and skipped files shorter than 2 lines.

Example:
    python merge_txt_files_improved.py op_text_files -o merged_annotations.txt
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from common import natural_sort_key, setup_logging

log = logging.getLogger(__name__)


def read_prediction(path: Path, second_line: bool) -> str | None:
    """Return the prediction text of one OCR output file, or None if it should be skipped."""
    # Tesseract ends its output with a form feed; treat it as whitespace.
    lines = path.read_text(encoding="utf-8").replace("\f", "\n").splitlines()
    if second_line:
        return lines[1].strip() if len(lines) >= 2 else None
    return " ".join(line.strip() for line in lines if line.strip())


def merge(input_folder: Path, output_file: Path, second_line: bool) -> tuple[int, int, int]:
    """Write the merged file; return (written, empty, failed) counts."""
    files = sorted((p for p in input_folder.iterdir() if p.is_file() and p.suffix == ".txt"), key=natural_sort_key)
    if not files:
        raise FileNotFoundError(f"No .txt files found in {input_folder}")
    log.info("Found %d .txt files in %s", len(files), input_folder)

    written = empty = failed = 0
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", encoding="utf-8") as out:
        for path in files:
            try:
                prediction = read_prediction(path, second_line)
            except (OSError, UnicodeDecodeError) as exc:
                failed += 1
                log.error("Failed to read %s: %s", path, exc)
                continue
            if prediction is None:
                failed += 1
                log.warning("%s has fewer than 2 lines; skipping", path)
                continue
            if not prediction:
                empty += 1
                log.debug("%s has no text", path)
            out.write(f"{path.as_posix()}\t{prediction}\n")
            written += 1
    return written, empty, failed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", type=Path, help="Folder of OCR output .txt files")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("merged_annotations.txt"),
        help="Merged output file (default: merged_annotations.txt)",
    )
    parser.add_argument(
        "--second-line", action="store_true", help="Use only line 2 of each file (original notebook behaviour)"
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if not args.input.is_dir():
        log.error("Input folder not found: %s", args.input.resolve())
        return 1
    try:
        written, empty, failed = merge(args.input, args.output, args.second_line)
    except (FileNotFoundError, OSError) as exc:
        log.error("%s", exc)
        return 1

    log.info("Wrote %d entries to %s (%d with empty predictions)", written, args.output, empty)
    if failed:
        log.warning("%d files skipped", failed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
