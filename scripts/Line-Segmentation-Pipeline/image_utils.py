"""Shared image helpers for the line-level preparation scripts."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import cv2
import numpy as np

IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"})
JPEG_QUALITY = 95


def natural_sort_key(name: str) -> list[int | str]:
    """Sort key that orders page_2 before page_10."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def list_images(folder: Path) -> list[Path]:
    """Return the image files directly inside `folder`, naturally sorted.

    Matches on suffix rather than globbing per extension, so files are not
    listed twice on case-insensitive filesystems (e.g. macOS) for `*.png` and `*.PNG`.
    """
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
    return sorted(files, key=lambda p: natural_sort_key(p.name))


def resolve_inputs(path: Path) -> list[Path]:
    """Accept either a single image file or a folder of images."""
    if path.is_file():
        return [path]
    if path.is_dir():
        return list_images(path)
    raise FileNotFoundError(f"Input path does not exist: {path}")


def load_grayscale(path: Path) -> np.ndarray:
    """Read any supported image as 8-bit grayscale.

    Handles 16-bit images and composites transparent pixels onto white, so
    transparent backgrounds don't turn black.
    """
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"Could not read image: {path}")

    if img.dtype == np.uint16:
        img = (img >> 8).astype(np.uint8)
    elif img.dtype != np.uint8:
        img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)

    if img.ndim == 2:
        return img
    if img.shape[2] == 4:
        alpha = img[:, :, 3:4].astype(np.float32) / 255.0
        rgb = img[:, :, :3].astype(np.float32)
        img = (rgb * alpha + 255.0 * (1.0 - alpha)).astype(np.uint8)
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def adjusted_otsu_threshold(gray: np.ndarray, high_cap: int, mid_cap: int, low_floor: int) -> tuple[int, float]:
    """Otsu threshold nudged by mean intensity: raised on bright pages, lowered on dark ones.

    Returns (threshold, raw_otsu_threshold).
    """
    otsu, _ = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mean_intensity = float(np.mean(gray))
    if mean_intensity > 200:
        threshold = min(otsu + 20, high_cap)
    elif mean_intensity > 150:
        threshold = min(otsu + 10, mid_cap)
    else:
        threshold = max(otsu - 10, low_floor)
    return int(threshold), float(otsu)


def binarize(
    gray: np.ndarray,
    adjust_with_mean: bool = True,
    high_cap: int = 240,
    mid_cap: int = 220,
    low_floor: int = 40,
) -> tuple[np.ndarray, int | None]:
    """Binarize to 0/255 with black text on a white background.

    Returns (binary_image, threshold_used); the threshold is None when the input
    was already two-level and only needed normalising.
    """
    if np.unique(gray).size <= 2:
        binary = np.where(gray > 128, 255, 0).astype(np.uint8)
        threshold = None
    else:
        if adjust_with_mean:
            threshold, _ = adjusted_otsu_threshold(gray, high_cap, mid_cap, low_floor)
        else:
            threshold = int(cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
        _, binary = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)

    # Text is assumed to be the minority of pixels; invert light-on-dark pages.
    if np.count_nonzero(binary == 0) > np.count_nonzero(binary == 255):
        binary = cv2.bitwise_not(binary)
    return binary, threshold


def save_image(img: np.ndarray, path: Path) -> None:
    """Write an image, creating parent folders; JPEGs use a fixed high quality."""
    path.parent.mkdir(parents=True, exist_ok=True)
    params = [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY] if path.suffix.lower() in {".jpg", ".jpeg"} else []
    if not cv2.imwrite(str(path), img, params):
        raise OSError(f"Could not write image: {path}")


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
