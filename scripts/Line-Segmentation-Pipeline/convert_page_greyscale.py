#!/usr/bin/env python3
"""Convert page images to binarized or grayscale (optionally noisy) images.

Examples:
    python convert_page_greyscale.py binarize page_4.png -o output/
    python convert_page_greyscale.py grayscale pages/ -o grayscale_output/
    python convert_page_greyscale.py grayscale pages/ -o noisy/ --noise gaussian --noise-amount 25 --seed 0
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import cv2
import numpy as np

from image_utils import binarize, load_grayscale, resolve_inputs, save_image, setup_logging

log = logging.getLogger(__name__)

NOISE_TYPES = ("gaussian", "salt_pepper", "speckle")


def add_noise(img: np.ndarray, noise_type: str, amount: float, rng: np.random.Generator) -> np.ndarray:
    """Add noise to a grayscale image.

    `amount` is 0-100: the standard deviation for gaussian noise, the percentage
    of pixels flipped for salt_pepper, and the percentage scale for speckle.
    """
    noisy = img.astype(np.float32)
    if noise_type == "gaussian":
        noisy += rng.normal(0.0, amount, img.shape)
    elif noise_type == "salt_pepper":
        prob = amount / 100.0
        r = rng.random(img.shape)
        noisy[r < prob / 2] = 0
        noisy[r > 1 - prob / 2] = 255
    elif noise_type == "speckle":
        noisy += noisy * rng.standard_normal(img.shape) * (amount / 100.0)
    else:
        raise ValueError(f"Unknown noise type: {noise_type}")
    return np.clip(noisy, 0, 255).astype(np.uint8)


def show_comparison(original: np.ndarray, result: np.ndarray, title: str) -> None:
    import matplotlib.pyplot as plt

    _, axes = plt.subplots(1, 2, figsize=(12, 6))
    for ax, img, label in zip(axes, (original, result), ("Original (grayscale)", title), strict=True):
        ax.imshow(img, cmap="gray", vmin=0, vmax=255)
        ax.set_title(label)
        ax.axis("off")
    plt.tight_layout()
    plt.show()


def process(args: argparse.Namespace) -> int:
    inputs = resolve_inputs(args.input)
    if not inputs:
        log.error("No images found in %s", args.input)
        return 1
    if args.show and len(inputs) > 1:
        log.warning("--show only works with a single input image; ignoring it")
        args.show = False

    rng = np.random.default_rng(args.seed) if args.command == "grayscale" else None
    log.info("Processing %d image(s) -> %s", len(inputs), args.output)

    failures = 0
    for i, path in enumerate(inputs, 1):
        out_path = args.output / f"{path.stem}.{args.ext}"
        try:
            gray = load_grayscale(path)
            if args.command == "binarize":
                result, threshold = binarize(gray, adjust_with_mean=not args.no_mean_adjust)
                detail = f"threshold={threshold}"
            else:
                result = cv2.equalizeHist(gray) if args.enhance_contrast else gray
                if args.noise:
                    result = add_noise(result, args.noise, args.noise_amount, rng)
                detail = f"noise={args.noise or 'none'}"
            save_image(result, out_path)
            log.info("[%d/%d] %s -> %s (%s)", i, len(inputs), path.name, out_path.name, detail)
            if args.show:
                show_comparison(gray, result, f"{args.command} ({detail})")
        except (OSError, ValueError, cv2.error) as exc:
            failures += 1
            log.error("[%d/%d] Failed on %s: %s", i, len(inputs), path.name, exc)

    log.info("Done: %d/%d succeeded", len(inputs) - failures, len(inputs))
    return 1 if failures else 0


def noise_amount(value: str) -> float:
    amount = float(value)
    if not 0 <= amount <= 100:
        raise argparse.ArgumentTypeError("must be between 0 and 100")
    return amount


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("input", type=Path, help="Image file or folder of images")
    common.add_argument("-o", "--output", type=Path, required=True, help="Output folder")
    common.add_argument("--ext", choices=("jpg", "png"), default="jpg", help="Output format (default: jpg)")
    common.add_argument("--show", action="store_true", help="Preview the result (single image only)")
    common.add_argument("-v", "--verbose", action="store_true")

    b = sub.add_parser("binarize", parents=[common], help="Otsu binarization, black text on white")
    b.add_argument("--no-mean-adjust", action="store_true", help="Use the plain Otsu threshold")

    g = sub.add_parser("grayscale", parents=[common], help="Grayscale conversion with optional noise")
    g.add_argument("--enhance-contrast", action="store_true", help="Apply histogram equalization")
    g.add_argument("--noise", choices=NOISE_TYPES, help="Add noise of this type (default: none)")
    g.add_argument("--noise-amount", type=noise_amount, default=25.0, help="Noise level 0-100 (default: 25)")
    g.add_argument("--seed", type=int, help="Random seed for reproducible noise")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    try:
        return process(args)
    except FileNotFoundError as exc:
        log.error("%s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
