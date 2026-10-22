#!/usr/bin/env python3
"""Generate Tesseract .lstmf training files from line images and their .box files.

Runs `tesseract <image> <output>/<name> -l <lang> lstm.train` for every image
that has a `<name>.box` next to it, then writes a list file with one .lstmf path
per line, which is what lstmtraining's --train_listfile / --eval_listfile expect.

Example:
    python STEP_3_gen_lstmf_files.py --images ../train_images -o ../train_lstmf --lang hin --jobs 8
"""

from __future__ import annotations

import argparse
import logging
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import list_images, setup_logging

log = logging.getLogger(__name__)


def build_command(image: Path, out_base: Path, args: argparse.Namespace) -> list[str]:
    cmd = ["tesseract", str(image), str(out_base)]
    if args.tessdata_dir:
        cmd += ["--tessdata-dir", str(args.tessdata_dir)]
    if args.psm is not None:
        cmd += ["--psm", str(args.psm)]
    return cmd + ["-l", args.lang, "lstm.train"]


def make_lstmf(image: Path, args: argparse.Namespace) -> Path | None:
    """Run tesseract for one image; return the .lstmf path, or None on failure."""
    out_base = args.output / image.stem
    lstmf = out_base.with_suffix(".lstmf")
    if args.skip_existing and lstmf.is_file():
        return lstmf
    result = subprocess.run(build_command(image, out_base, args), capture_output=True, text=True)
    if result.returncode != 0 or not lstmf.is_file():
        log.error("%s: tesseract failed (exit %d): %s", image.name, result.returncode, result.stderr.strip()[-300:])
        return None
    log.debug("%s -> %s", image.name, lstmf.name)
    return lstmf


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--images", type=Path, required=True, help="Folder of line images with .box files")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Folder for .lstmf files")
    parser.add_argument("--lang", default="hin", help="Tesseract language/model to load (default: hin)")
    parser.add_argument("--tessdata-dir", type=Path, help="Folder containing <lang>.traineddata")
    parser.add_argument("--psm", type=int, help="Page segmentation mode, e.g. 13 for raw single lines (default: unset)")
    parser.add_argument("--list-file", type=Path, help="List of .lstmf paths to write (default: <output>.txt)")
    parser.add_argument("--jobs", type=int, default=1, help="Parallel tesseract processes (default: 1)")
    parser.add_argument("--skip-existing", action="store_true", help="Don't regenerate .lstmf files that exist")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    if shutil.which("tesseract") is None:
        log.error("tesseract not found on PATH")
        return 1
    if not args.images.is_dir():
        log.error("Image folder not found: %s", args.images)
        return 1

    images = []
    for image in list_images(args.images):
        if image.with_suffix(".box").is_file():
            images.append(image)
        else:
            log.warning("No .box file for %s; skipping", image.name)
    if not images:
        log.error("No images with .box files in %s", args.images)
        return 1

    args.output.mkdir(parents=True, exist_ok=True)
    log.info("Generating .lstmf files for %d images with %d job(s)", len(images), args.jobs)
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(lambda image: make_lstmf(image, args), images))

    lstmfs = [p for p in results if p is not None]
    list_file = args.list_file or args.output.with_suffix(".txt")
    list_file.write_text("".join(f"{p.as_posix()}\n" for p in lstmfs), encoding="utf-8")

    failed = len(images) - len(lstmfs)
    log.info("Generated %d .lstmf files; list written to %s", len(lstmfs), list_file)
    if failed:
        log.error("%d images failed", failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
