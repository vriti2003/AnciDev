#!/usr/bin/env python3
"""Copy the line images listed in an annotation file (e.g. val.txt) into a separate folder.

Each row's first whitespace-separated token is the image address. It is resolved
as an absolute path, then relative to --images, then by filename anywhere under
--images (an address without an extension matches any image with that stem).
Reports of copied and missing addresses are written to the output folder as CSV.

Example:
    python extract_lines.py val.txt --images line_images -o selected_lines
"""

from __future__ import annotations

import argparse
import csv
import logging
import shutil
import sys
from pathlib import Path

from common import read_entries, setup_logging

log = logging.getLogger(__name__)

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp")


class ImageIndex:
    """Filename and stem lookup over every image under a folder, built once."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.by_name: dict[str, Path] = {}
        self.by_stem: dict[str, Path] = {}
        for path in sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS):
            if path.name in self.by_name:
                log.warning("Duplicate filename %s; using %s", path.name, self.by_name[path.name])
                continue
            self.by_name[path.name] = path
            self.by_stem.setdefault(path.stem, path)
        log.info("Indexed %d images under %s", len(self.by_name), root)

    def find(self, address: str) -> Path | None:
        p = Path(address)
        if p.is_absolute():
            return p if p.is_file() else None
        if (candidate := self.root / p).is_file():
            return candidate
        if p.suffix:
            return self.by_name.get(p.name)
        return self.by_stem.get(p.name)


def copy_images(addresses: list[str], index: ImageIndex, out_dir: Path) -> tuple[list[dict], list[dict]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    copied: list[dict] = []
    missing: list[dict] = []
    written: dict[str, Path] = {}  # output filename -> source, for this run

    for address in addresses:
        source = index.find(address)
        if source is None:
            missing.append({"address": address})
            continue
        if written.get(source.name) == source:
            log.debug("%s listed more than once; already copied", address)
            continue

        dest = out_dir / source.name
        n = 1
        while dest.name in written:  # a different source with the same filename
            dest = out_dir / f"{source.stem}_{n}{source.suffix}"
            n += 1
        shutil.copy2(source, dest)
        written[dest.name] = source
        copied.append({"address": address, "found_path": str(source), "copied_to": str(dest)})
    return copied, missing


def write_report(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("annotations", type=Path, help="Annotation file whose first column is the image address")
    parser.add_argument("--images", type=Path, default=Path("line_images"), help="Image folder (default: line_images)")
    parser.add_argument(
        "-o", "--output", type=Path, default=Path("selected_lines"), help="Output folder (default: selected_lines)"
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if not args.annotations.is_file():
        log.error("Annotation file not found: %s", args.annotations)
        return 1
    if not args.images.is_dir():
        log.error("Image folder not found: %s", args.images)
        return 1

    try:
        addresses = [address for _, address, _ in read_entries(args.annotations)]
        log.info("Read %d addresses from %s", len(addresses), args.annotations)
        copied, missing = copy_images(addresses, ImageIndex(args.images), args.output)
        write_report(args.output / "copied_report.csv", copied, ["address", "found_path", "copied_to"])
        write_report(args.output / "missing_report.csv", missing, ["address"])
    except (OSError, UnicodeDecodeError) as exc:
        log.error("%s", exc)
        return 1

    log.info("Copied %d images to %s; %d missing", len(copied), args.output, len(missing))
    for row in missing[:10]:
        log.warning("Missing: %s", row["address"])
    if len(missing) > 10:
        log.warning("... and %d more (see missing_report.csv)", len(missing) - 10)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
