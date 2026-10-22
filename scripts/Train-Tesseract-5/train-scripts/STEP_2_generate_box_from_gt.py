#!/usr/bin/env python3
"""Generate Tesseract line-level .box files from ground-truth text.

For each `<texts>/<name>.txt` with a matching image `<images>/<name>.<ext>`,
writes `<output>/<name>.box` with one box per character, each spanning the whole
line image (`<char> 0 0 <width> <height> 0`). Write the boxes next to the images
(the default), since `tesseract ... lstm.train` in STEP_3 looks for them there.

Example:
    python STEP_2_generate_box_from_gt.py --images ../train_images --texts ../train_texts
"""

from __future__ import annotations

import argparse
import logging
import sys
import unicodedata
from pathlib import Path

from PIL import Image

from common import IMAGE_EXTENSIONS, natural_sort_key, setup_logging

log = logging.getLogger(__name__)


def find_image(images: Path, stem: str) -> Path | None:
    for ext in IMAGE_EXTENSIONS:
        if (candidate := images / f"{stem}{ext}").is_file():
            return candidate
    return None


def box_lines(text: str, width: int, height: int, line_end_tab: bool) -> list[str]:
    lines = [f"{ch} 0 0 {width} {height} 0" for ch in text]
    if line_end_tab:
        lines.append(f"\t 0 0 {width} {height} 0")
    return lines


def generate(images: Path, texts: Path, output: Path, normalize: str | None, line_end_tab: bool) -> tuple[int, int]:
    """Return (written, skipped)."""
    output.mkdir(parents=True, exist_ok=True)
    written = skipped = 0
    for txt in sorted(texts.glob("*.txt"), key=natural_sort_key):
        image = find_image(images, txt.stem)
        if image is None:
            log.warning("No image for %s", txt.name)
            skipped += 1
            continue
        try:
            text = txt.read_text(encoding="utf-8").strip()
            if normalize:
                text = unicodedata.normalize(normalize, text)
            if not text:
                log.warning("%s is empty; skipping", txt.name)
                skipped += 1
                continue
            with Image.open(image) as im:
                width, height = im.size
            box = output / f"{txt.stem}.box"
            box.write_text("\n".join(box_lines(text, width, height, line_end_tab)) + "\n", encoding="utf-8")
            written += 1
        except (OSError, UnicodeDecodeError) as exc:
            log.error("Failed on %s: %s", txt.name, exc)
            skipped += 1
    return written, skipped


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--images", type=Path, required=True, help="Folder of line images, e.g. ../train_images")
    parser.add_argument("--texts", type=Path, required=True, help="Folder of ground-truth .txt files from STEP_1")
    parser.add_argument("-o", "--output", type=Path, help="Folder for .box files (default: same as --images)")
    parser.add_argument(
        "--normalize", choices=("NFC", "NFD", "NFKC", "NFKD"), help="Unicode-normalize text first (default: none)"
    )
    parser.add_argument(
        "--line-end-tab", action="store_true", help="Append the tab box that marks the end of a text line"
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    for folder in (args.images, args.texts):
        if not folder.is_dir():
            log.error("Folder not found: %s", folder)
            return 1
    output = args.output or args.images
    written, skipped = generate(args.images, args.texts, output, args.normalize, args.line_end_tab)
    log.info("Wrote %d box files to %s", written, output)
    if skipped:
        log.warning("%d files skipped", skipped)
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main())
