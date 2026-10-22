#!/usr/bin/env python3
"""Compute corpus-level Character Error Rate (CER) and Word Error Rate (WER).

Input rows are `<prediction>****<ground_truth>`, as written by match_annotations.py.
Both rates are total Levenshtein distance (insertions + deletions + substitutions)
divided by total reference length, at character (Unicode code point) and
whitespace-separated word level respectively.

Example:
    python calculate_cer_wer.py matched_annotations.txt -o cer_wer_results.txt --per-line per_line.csv
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from common import setup_logging

log = logging.getLogger(__name__)

SEPARATOR = "****"


def levenshtein_distance(a: Sequence, b: Sequence) -> int:
    """Edit distance between two sequences (of characters or words)."""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, item_a in enumerate(a, 1):
        current = [i]
        for j, item_b in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (item_a != item_b)))
        previous = current
    return previous[-1]


def calculate_cer(predicted: str, ground_truth: str) -> tuple[int, int]:
    """Return (character edit distance, reference length)."""
    return levenshtein_distance(predicted, ground_truth), len(ground_truth)


def calculate_wer(predicted: str, ground_truth: str) -> tuple[int, int]:
    """Return (word edit distance, reference word count)."""
    gt_words = ground_truth.split()
    return levenshtein_distance(predicted.split(), gt_words), len(gt_words)


def rate(distance: int, length: int) -> float:
    return distance / length * 100 if length else 0.0


@dataclass
class Totals:
    lines: int = 0
    skipped: int = 0
    cer_distance: int = 0
    cer_length: int = 0
    wer_distance: int = 0
    wer_length: int = 0
    rows: list[dict] = field(default_factory=list)

    @property
    def cer(self) -> float:
        return rate(self.cer_distance, self.cer_length)

    @property
    def wer(self) -> float:
        return rate(self.wer_distance, self.wer_length)


def evaluate(path: Path, separator: str, normalize: str | None) -> Totals:
    totals = Totals()
    with path.open(encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.rstrip("\r\n")
            if not line.strip():
                continue
            # Ground truth never contains the separator (match_annotations.py drops those rows),
            # so splitting on the last one is safe even if a prediction contains it.
            predicted, sep, ground_truth = line.rpartition(separator)
            if not sep:
                log.warning("%s:%d: missing %r separator; skipping", path, lineno, separator)
                totals.skipped += 1
                continue
            predicted, ground_truth = predicted.strip(), ground_truth.strip()
            if normalize:
                predicted = unicodedata.normalize(normalize, predicted)
                ground_truth = unicodedata.normalize(normalize, ground_truth)

            cer_d, cer_n = calculate_cer(predicted, ground_truth)
            wer_d, wer_n = calculate_wer(predicted, ground_truth)
            totals.lines += 1
            totals.cer_distance += cer_d
            totals.cer_length += cer_n
            totals.wer_distance += wer_d
            totals.wer_length += wer_n
            totals.rows.append(
                {
                    "line": lineno,
                    "predicted": predicted,
                    "ground_truth": ground_truth,
                    "cer": round(rate(cer_d, cer_n), 4),
                    "wer": round(rate(wer_d, wer_n), 4),
                }
            )
    return totals


def format_report(totals: Totals, input_file: Path, normalize: str | None) -> str:
    return "\n".join(
        [
            "CER and WER Calculation Results",
            "=" * 60,
            "",
            f"Input file: {input_file}",
            f"Unicode normalization: {normalize or 'none'}",
            f"Total lines processed: {totals.lines}",
            f"Lines skipped (bad format): {totals.skipped}",
            "",
            "Character Error Rate (CER):",
            f"  Total character edit distance: {totals.cer_distance}",
            f"  Total reference characters: {totals.cer_length}",
            f"  Overall CER: {totals.cer:.4f}%",
            "",
            "Word Error Rate (WER):",
            f"  Total word edit distance: {totals.wer_distance}",
            f"  Total reference words: {totals.wer_length}",
            f"  Overall WER: {totals.wer:.4f}%",
            "",
        ]
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", type=Path, help="Matched predictions file (matched_annotations.txt)")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("cer_wer_results.txt"),
        help="Summary report file (default: cer_wer_results.txt)",
    )
    parser.add_argument("--per-line", type=Path, help="Also write per-line CER/WER to this CSV file")
    parser.add_argument("--samples", type=int, default=5, help="Number of sample lines to log (default: 5)")
    parser.add_argument(
        "--normalize",
        choices=("NFC", "NFD", "NFKC", "NFKD"),
        help="Unicode-normalize both texts before scoring (default: none)",
    )
    parser.add_argument(
        "--separator", default=SEPARATOR, help=f"Prediction/ground-truth separator (default: {SEPARATOR})"
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if not args.input.is_file():
        log.error("Input file not found: %s", args.input)
        return 1

    try:
        totals = evaluate(args.input, args.separator, args.normalize)
    except (OSError, UnicodeDecodeError) as exc:
        log.error("%s", exc)
        return 1
    if totals.lines == 0:
        log.error("No valid lines in %s", args.input)
        return 1

    for row in totals.rows[: args.samples]:
        log.info("Line %d  CER %.2f%%  WER %.2f%%", row["line"], row["cer"], row["wer"])
        log.info("  predicted:    %s", row["predicted"][:80])
        log.info("  ground truth: %s", row["ground_truth"][:80])

    report = format_report(totals, args.input, args.normalize)
    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        if args.per_line:
            with args.per_line.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["line", "predicted", "ground_truth", "cer", "wer"])
                writer.writeheader()
                writer.writerows(totals.rows)
    except OSError as exc:
        log.error("%s", exc)
        return 1

    print(report)
    log.info("Report saved to %s", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
