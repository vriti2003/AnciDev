# Tesseract 5 Evaluation

These scripts evaluate a Tesseract 5 model on the AnciDev validation lines. They select the validation images, collect the OCR output for each image, pair each prediction with its ground truth and report the Character Error Rate (CER) and Word Error Rate (WER).

```
val.txt ─► extract_lines.py ─► selected_lines/ ─► tesseract ─► op_text_files/
                                                                    │
            merge_txt_files_improved.py ◄───────────────────────────┘
                     │
                     ▼
          merged_annotations.txt ─► match_annotations.py ─► matched_annotations.txt
                                         ▲ val.txt                    │
                                                                      ▼
                                                    calculate_cer_wer.py ─► cer_wer_results.txt
```

`val.txt` comes from [`../../Line-Segmentation-Pipeline/train_test.py`](../../Line-Segmentation-Pipeline/README.md). The scripts in [`../train-scripts/`](../train-scripts/README.md) prepare the training data, and [`../train-scripts/TRAIN.md`](../train-scripts/TRAIN.md) covers fine-tuning the model.

## Contents

| Script | Purpose |
| --- | --- |
| [`extract_lines.py`](extract_lines.py) | Copies the line images listed in `val.txt` into one folder, ready for OCR. |
| [`merge_txt_files_improved.py`](merge_txt_files_improved.py) | Merges the per-image OCR output `.txt` files into a single predictions file. |
| [`match_annotations.py`](match_annotations.py) | Pairs each prediction with its ground truth by image name. |
| [`calculate_cer_wer.py`](calculate_cer_wer.py) | Computes corpus-level CER and WER, with optional per-line scores. |
| [`common.py`](common.py) | Shared helpers used by the other scripts. It is not run directly. |

## Requirements

- Python 3.10 or newer. The scripts use only the standard library, so there is nothing to `pip install`.
- [Tesseract 5](https://tesseract-ocr.github.io/tessdoc/Installation.html) and a `.traineddata` model, for the OCR step.

You can run the scripts from any working directory, because each script finds `common.py` in its own folder.

## Quick start

```bash
cd scripts/Train-Tesseract-5/common-utils
MODEL=san_finetuned                # name of your .traineddata, without the extension
TESSDATA=/path/to/tessdata         # folder that contains $MODEL.traineddata

# 1. Collect the validation line images
python extract_lines.py val.txt --images line_images -o selected_lines

# 2. Run OCR on each line (--psm 7 treats the image as a single text line)
mkdir -p op_text_files
for img in selected_lines/*.jpg; do
    tesseract "$img" "op_text_files/$(basename "${img%.*}")" \
        --tessdata-dir "$TESSDATA" -l "$MODEL" --psm 7
done

# 3. Merge the predictions, pair them with the ground truth and score them
python merge_txt_files_improved.py op_text_files -o merged_annotations.txt
python match_annotations.py merged_annotations.txt val.txt -o matched_annotations.txt
python calculate_cer_wer.py matched_annotations.txt -o cer_wer_results.txt --per-line per_line.csv
```

## File formats

| File | Row format | Written by |
| --- | --- | --- |
| `val.txt` | `line_images/<name>.jpg<TAB or space><ground truth>` | `train_test.py` or the `train-scripts/` steps |
| `op_text_files/<name>.txt` | Raw Tesseract output for one line image | `tesseract` |
| `merged_annotations.txt` | `op_text_files/<name>.txt<TAB><prediction>` | `merge_txt_files_improved.py` |
| `matched_annotations.txt` | `<prediction>****<ground truth>` | `match_annotations.py` |

Every script that reads `<path> <text>` rows splits at the first tab or space. This means it accepts both the tab-separated files from `train_test.py` and the space-separated files the original training notebooks wrote. Rows are matched on the file stem, so `op_text_files/12_book.txt` pairs with `line_images/12_book.jpg`.

## Scripts

### `extract_lines.py`

The script takes the first token of each row as the image address and resolves it in this order:

1. as an absolute path
2. relative to `--images`
3. by filename anywhere under `--images`. An address without an extension matches an image with the same stem.

The folder is indexed once at the start, so lookups stay fast on large datasets. Re-running the script into the same output folder overwrites files in place instead of creating duplicates. When two different source images share a filename, the second is saved as `<name>_1.<ext>`.

| Option | Default | Description |
| --- | --- | --- |
| `annotations` | *required* | Annotation file whose first column holds the image address |
| `--images` | `line_images` | Folder to search for images, recursively |
| `-o`, `--output` | `selected_lines` | Destination folder |
| `-v`, `--verbose` | off | Debug logging |

The script writes `copied_report.csv` and `missing_report.csv` to the output folder. It exits with code **1** if any address could not be found, so incomplete evaluation sets don't go unnoticed.

### `merge_txt_files_improved.py`

This script reads every `.txt` file in the input folder, in natural order, and writes one `<path>\t<prediction>` row per file.

The prediction is every non-blank line of the file joined with spaces. Tesseract's trailing form feed is ignored. A file with no text gives an **empty prediction**, which is still written, so a line the model failed to read counts as 100% error rather than disappearing from the score.

| Option | Default | Description |
| --- | --- | --- |
| `input` | *required* | Folder of OCR output `.txt` files |
| `-o`, `--output` | `merged_annotations.txt` | Merged output file |
| `--second-line` | off | Reproduces the original notebook, which used only line 2 of each file and skipped files with fewer than 2 lines |
| `-v`, `--verbose` | off | Logs each file that has an empty prediction |

> `--second-line` exists only to reproduce older results. It silently drops one-line and empty outputs, which makes CER and WER look better than they are.

### `match_annotations.py`

This script pairs each ground-truth row with the prediction of the same name. The output follows the order of the ground-truth file. Ground-truth rows with no prediction are counted, logged and left out of the output.

| Option | Default | Description |
| --- | --- | --- |
| `predictions` | *required* | `merged_annotations.txt` |
| `ground_truth` | *required* | Ground-truth file, such as `val.txt` |
| `-o`, `--output` | `matched_annotations.txt` | Output file |
| `--separator` | `****` | String placed between the prediction and the ground truth |
| `--unmatched` | none | Also writes the unmatched image names to this file |
| `-v`, `--verbose` | off | Debug logging |

The script also skips ground-truth rows that have empty text or contain the separator, and logs a warning for each. It exits with code **1** if nothing matched, which usually means the two files use different image names.

### `calculate_cer_wer.py`

**CER** is the total character-level Levenshtein distance divided by the total number of ground-truth characters. Characters are counted as Unicode code points. **WER** is the same calculation over whitespace-separated words. Both are corpus-level rates: the distances are summed over all lines before dividing, rather than averaging per-line rates.

| Option | Default | Description |
| --- | --- | --- |
| `input` | *required* | `matched_annotations.txt` |
| `-o`, `--output` | `cer_wer_results.txt` | Summary report. It is also printed to stdout |
| `--per-line` | none | CSV with each line's `line, predicted, ground_truth, cer, wer` |
| `--samples` | `5` | Number of example lines to log |
| `--normalize {NFC,NFD,NFKC,NFKD}` | none | Unicode-normalizes both texts before scoring |
| `--separator` | `****` | Separator between the prediction and the ground truth |
| `-v`, `--verbose` | off | Debug logging |

**Unicode normalization.** Devanagari letters, especially those with a nukta, can be encoded as different code-point sequences that render identically. Without normalization, such pairs count as errors. Use `--normalize NFC` unless you need numbers comparable with results scored without it. The report records which setting was used.

## Logging and exit codes

All scripts log to stderr with timestamps. Add `-v` for debug output. Each script exits with code **0** on success and **1** on invalid input, unreadable files or the failure conditions described above. This makes it safe to chain the scripts with `&&` in shell scripts and CI jobs.

Run any script with `--help` for its full usage.
