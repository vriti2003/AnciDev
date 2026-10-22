# Line Segmentation Pipeline

These scripts turn page images of AnciDev manuscripts into line-level images, each paired with its ground-truth text. They then split the paired lines into `train.txt` and `val.txt` for training a handwritten text recognition (HTR) model.

```
page images ──► line_level_images.py ──► line images + annotations.txt (one per book)
                                                   │
                                                   ▼
                                train_test.py ──► train.txt / val.txt
```

`convert_page_greyscale.py` and `png_to_jpg_converter.py` are optional preprocessing tools.

## Contents

| Script | Purpose |
| --- | --- |
| [`line_level_images.py`](line_level_images.py) | Segments page images into line images and pairs each line with its text. |
| [`train_test.py`](train_test.py) | Merges the per-book annotations and writes a seeded, reproducible train/val split. |
| [`convert_page_greyscale.py`](convert_page_greyscale.py) | Binarizes page images, or converts them to grayscale with optional synthetic noise. |
| [`png_to_jpg_converter.py`](png_to_jpg_converter.py) | Converts a folder tree of line images to grayscale JPEG, cropping each PNG to its text. |
| [`image_utils.py`](image_utils.py) | Shared helpers used by the other scripts. It is not run directly. |

## Requirements

- Python 3.10 or newer
- `numpy`, `opencv-python` and `matplotlib`. Only the `--show` preview uses `matplotlib`.

Install them from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

You can run the scripts from any working directory, because each script finds `image_utils.py` in its own folder.

## Dataset layout

Download the dataset from [Google Drive](https://drive.google.com/drive/folders/1wOqHgSUPieIoBwQ1ACn6ixpOxBuVo3T6?usp=sharing). The link is also in the [main README](../../README.md). The scripts expect one folder per book:

```
manuscript_dataset/
└── <collection>/                    e.g. Archive_Org
    └── <book>/
        ├── page_level/
        │   └── images/              page_1.png, page_2.png, ...
        └── line_level/
            ├── text/                page_1.txt, page_2.txt, ...   (input)
            └── line_images/         line images + annotations.txt (generated)
```

Each `page_N.txt` holds the transcription of `page_N.<ext>`, one line of text per line on the page, in top-to-bottom order. Blank lines are ignored.

Supported image formats are `.png`, `.jpg`, `.jpeg`, `.bmp`, `.tif` and `.tiff`. Pages are processed in natural order, so `page_2` comes before `page_10`.

## Quick start

```bash
cd scripts/Line-Segmentation-Pipeline
BOOK=Hanuman_Chalisa
ROOT=../../manuscript_dataset/Archive_Org

# 1. Segment one book into lines
python line_level_images.py \
    --images "$ROOT/$BOOK/page_level/images" \
    --text   "$ROOT/$BOOK/line_level/text" \
    --output "$ROOT/$BOOK/line_level/line_images" \
    --book   "$BOOK"

# 2. Build train/val splits from every book under the collection
python train_test.py "$ROOT" -o splits/
```

To segment every book in a collection, use a loop:

```bash
for dir in "$ROOT"/*/; do
    book=$(basename "$dir")
    python line_level_images.py \
        --images "$dir/page_level/images" --text "$dir/line_level/text" \
        --output "$dir/line_level/line_images" --book "$book" || echo "FAILED: $book"
done
```

## Scripts

### `line_level_images.py`

The script processes each page in five steps:

1. Binarizes the page using Otsu's threshold, adjusted for overall brightness, so text ends up black on a white background.
2. Finds text lines from the horizontal ink projection, which is the count of dark pixels in each row.
3. Crops each line, adds padding above and below, trims blank columns and drops strips too small to be text.
4. Saves each line as `<n>_<book>.jpg`. The number `n` keeps counting across all pages of the book.
5. Pairs the i-th line image of a page with the i-th line of that page's text file.

| Option | Default | Description |
| --- | --- | --- |
| `--images` | *required* | Folder of page images |
| `--text` | *required* | Folder of `<page>.txt` ground-truth files |
| `--output` | *required* | Folder for line images and the annotations file |
| `--book` | *required* | Book name used in line image filenames |
| `--annotations` | `annotations.txt` | Annotations filename inside `--output` |
| `--start-index` | `1` | Number of the first line image |
| `--peak-ratio` | `0.2` | A row counts as text if its ink exceeds this fraction of the densest row… |
| `--mean-ratio` | `0.5` | …or this fraction of the mean non-empty row, whichever threshold is higher |
| `--padding` | `5` | Rows of padding added above and below each line |
| `--min-height` | `10` | Lines shorter than this many pixels are dropped |
| `--min-width` | `20` | Lines narrower than this many pixels are dropped |
| `-v`, `--verbose` | off | Also logs the binarization threshold used for each page |

**Output.** The annotations file has one tab-separated row per line:

```
1_Hanuman_Chalisa.jpg	<text of line 1>
2_Hanuman_Chalisa.jpg	<text of line 2>
3_Hanuman_Chalisa.jpg	[NO_TEXT]         ← more line images than text lines on this page
[NO_IMAGE]	<text>                      ← more text lines than line images on this page
```

When a page's line-image count and text-line count differ, the script logs a warning. Check those pages before training, because a mismatch usually means the lines on that page are misaligned with their text.

**Tuning segmentation.** If lines are split into several pieces, lower `--peak-ratio` and `--mean-ratio`. If neighbouring lines are merged, raise them. Specks or stray marks detected as lines can be removed by raising `--min-height` and `--min-width`. Tune on a single book, compare the warnings, then apply the same values to the whole collection.

> Re-running into the same `--output` folder overwrites `annotations.txt` and any line images with the same names. Images left over from an earlier run that produced more lines are not deleted, so clear the folder before re-running.

### `train_test.py`

This script finds every `*/line_images/annotations.txt` under the dataset root and shuffles all rows with a fixed seed. It then writes `train.txt` and `val.txt`, prefixing each image path with `line_images/`. It skips the `[NO_TEXT]` and `[NO_IMAGE]` rows, as well as malformed rows, and reports how many it skipped.

```bash
python train_test.py ../../manuscript_dataset/Archive_Org -o splits/ --train-ratio 0.8 --seed 42
```

| Option | Default | Description |
| --- | --- | --- |
| `base` | *required* | Dataset root to search |
| `-o`, `--output` | `.` | Output folder for `train.txt` and `val.txt` |
| `--train-ratio` | `0.8` | Fraction of rows used for training, between 0 and 1 |
| `--seed` | `42` | Shuffle seed. The same seed and data give the same split on any machine |
| `--prefix` | `line_images/` | Prefix added to each image path |
| `--keep-unmatched` | off | Keeps the `[NO_TEXT]` and `[NO_IMAGE]` rows |
| `-v`, `--verbose` | off | Debug logging |

Line image names include the book name, so images from all books can be collected into one `line_images/` folder next to `train.txt` without filename clashes.

### `convert_page_greyscale.py`

This script has two subcommands. Each takes a single image or a folder of images and writes `<name>.<ext>` files to the output folder.

```bash
# Binarize (black text on white)
python convert_page_greyscale.py binarize pages/ -o binarized/ --ext png

# Grayscale, optionally with contrast enhancement and synthetic noise for augmentation
python convert_page_greyscale.py grayscale pages/ -o noisy/ --noise gaussian --noise-amount 25 --seed 0

# Preview a single image before and after
python convert_page_greyscale.py binarize page_4.png -o out/ --show
```

| Option | Applies to | Default | Description |
| --- | --- | --- | --- |
| `input` | both | *required* | Image file or folder |
| `-o`, `--output` | both | *required* | Output folder |
| `--ext {jpg,png}` | both | `jpg` | Output format. Prefer `png` for binarized images, because JPEG adds compression artifacts |
| `--show` | both | off | Shows the original and the result side by side. Works with a single image only |
| `--no-mean-adjust` | `binarize` | off | Uses the plain Otsu threshold, without the brightness adjustment |
| `--enhance-contrast` | `grayscale` | off | Applies histogram equalization |
| `--noise {gaussian,salt_pepper,speckle}` | `grayscale` | none | Type of noise to add |
| `--noise-amount` | `grayscale` | `25` | Noise level from 0 to 100: the standard deviation for `gaussian`, the percentage of pixels flipped for `salt_pepper`, and the strength for `speckle` |
| `--seed` | `grayscale` | random | Seed that makes the noise reproducible |

### `png_to_jpg_converter.py`

This script walks a folder tree recursively:

- Each `.png` is converted to grayscale, cropped to the bounding box of its dark pixels and saved as `<name>.jpg` beside the original.
- Each colour `.jpg` is converted to grayscale in place. JPEGs that are already grayscale are left untouched, so they are not re-compressed.

```bash
python png_to_jpg_converter.py line_images_copy/ --delete-png
```

| Option | Default | Description |
| --- | --- | --- |
| `directory` | *required* | Root folder to process |
| `--delete-png` | off | Deletes each PNG after it has been converted successfully |
| `--dark-threshold` | `128` | Pixels darker than this value (0–255) count as ink when cropping |
| `-v`, `--verbose` | off | Logs every converted file |

If `<name>.jpg` already exists, the matching PNG is skipped and left in place, so existing files are never overwritten.

> The script modifies files in place. Run it on a copy of your data.

## Logging and exit codes

All scripts log to stderr with timestamps. Add `-v` for debug output.

A file that fails to process is logged and skipped, and the run continues with the next file. Each script exits with code **0** when every file succeeds and **1** when the input is invalid or any file fails. This makes it safe to chain the scripts in shell pipelines or CI jobs.

Run any script with `--help` for its full usage.
