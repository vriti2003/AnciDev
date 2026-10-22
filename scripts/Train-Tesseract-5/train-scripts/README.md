# Tesseract 5 Fine-Tuning Data Preparation

These scripts turn the AnciDev line images and their transcriptions into the `.lstmf` files that `lstmtraining` uses to fine-tune a Tesseract 5 model. The model is then evaluated with the scripts in [`../common-utils/`](../common-utils/README.md).

```
train.txt / val.txt ─► STEP_0C ─► *_images/ + *_refined.txt
                                       │
                         STEP_1 ─► *_texts/<name>.txt
                                       │
                         STEP_2 ─► *_images/<name>.box
                                       │
                         STEP_3 ─► *_lstmf/<name>.lstmf + *_lstmf.txt (list file)
                                       │
                         lstmtraining  (see TRAIN.md)
```

`train.txt` and `val.txt` come from [`../../Line-Segmentation-Pipeline/train_test.py`](../../Line-Segmentation-Pipeline/README.md). `STEP_0A` is an optional step for synthetic data.

## Contents

| Script | Purpose |
| --- | --- |
| [`STEP_0A_arrange_syn_images.py`](STEP_0A_arrange_syn_images.py) | Flattens per-font synthetic image folders into one folder. |
| [`STEP_0C_arrange_images_texts.py`](STEP_0C_arrange_images_texts.py) | Copies the images in a split file into one folder and writes a refined list. |
| [`STEP_1_prepare_ground_truth.py`](STEP_1_prepare_ground_truth.py) | Writes one ground-truth `.txt` file per image. |
| [`STEP_2_generate_box_from_gt.py`](STEP_2_generate_box_from_gt.py) | Writes a line-level `.box` file per image. |
| [`STEP_3_gen_lstmf_files.py`](STEP_3_gen_lstmf_files.py) | Runs Tesseract to produce `.lstmf` files and the list file `lstmtraining` needs. |
| [`TRAIN.md`](TRAIN.md) | Fine-tuning, packaging and evaluation commands, to run after STEP_3. |
| [`common.py`](common.py) | Shared helpers used by the other scripts. It is not run directly. |

## Requirements

- Python 3.10 or newer, with `pillow` installed by running `pip install -r requirements.txt` from the repository root.
- [Tesseract 5](https://tesseract-ocr.github.io/tessdoc/Installation.html), including its training tools `lstmtraining` and `combine_tessdata`.
- A base model to fine-tune. It must be a **`tessdata_best`** (floating-point) `.traineddata` file. The integer `tessdata_fast` models that package managers install cannot be fine-tuned.

## Quick start

The paths match the original notebooks: the scripts run from this folder, and the data sits one level up in `scripts/Train-Tesseract-5/`.

```bash
cd scripts/Train-Tesseract-5/train-scripts

for split in train val; do
    python STEP_0C_arrange_images_texts.py ../$split.txt -d ../${split}_images -o ../${split}_refined.txt
    python STEP_1_prepare_ground_truth.py ../${split}_refined.txt -o ../${split}_texts
    python STEP_2_generate_box_from_gt.py --images ../${split}_images --texts ../${split}_texts
    python STEP_3_gen_lstmf_files.py --images ../${split}_images -o ../${split}_lstmf --lang hin --jobs 8
done
# Produces ../train_lstmf.txt and ../val_lstmf.txt for lstmtraining
```

Each script exits with a non-zero code when something goes wrong, so you can chain the steps with `&&` to stop at the first failure. See [Logging and exit codes](#logging-and-exit-codes).

## Scripts

### `STEP_0A_arrange_syn_images.py`

This script copies `<source>/<font>/<file>` to `<output>/<font>_<file>`. Hidden files such as `.DS_Store` are skipped.

| Option | Default | Description |
| --- | --- | --- |
| `source` | `../images` | Folder of per-font subfolders |
| `-o`, `--output` | `../syn_images` | Destination folder |
| `--separator` | `_` | String that joins the folder and file names |

### `STEP_0C_arrange_images_texts.py`

This script reads `<image path><TAB or space><text>` rows and copies each image into `--dest`. It then writes the refined list as `<new path>\t<text>` rows.

Rows are skipped, with a warning, when the image is missing, the text is empty, or a different image already uses the same filename. Any skipped row makes the script exit with code 1.

| Option | Default | Description |
| --- | --- | --- |
| `split_file` | *required* | `train.txt` or `val.txt` |
| `-d`, `--dest` | *required* | Folder to copy the images into |
| `-o`, `--output` | *required* | Refined list to write |
| `--root` | the split file's folder | Base folder for resolving relative image paths |

### `STEP_1_prepare_ground_truth.py`

This script writes `<output>/<image stem>.txt` containing each row's text. It warns when two rows share a stem.

| Option | Default | Description |
| --- | --- | --- |
| `list_file` | *required* | Refined list from STEP_0C |
| `-o`, `--output` | *required* | Folder for the `.txt` files |

### `STEP_2_generate_box_from_gt.py`

For each ground-truth file with a matching image, this script writes `<name>.box` with one line per character: `<char> 0 0 <width> <height> 0`. Every box spans the whole image, because the line is the unit of training. Images can be `.jpg`, `.png`, `.tif` or `.bmp`.

| Option | Default | Description |
| --- | --- | --- |
| `--images` | *required* | Folder of line images |
| `--texts` | *required* | Folder of ground-truth `.txt` files |
| `-o`, `--output` | same as `--images` | Folder for the `.box` files. Keep the default: STEP_3 looks for each `.box` file next to its image |
| `--normalize {NFC,NFD,NFKC,NFKD}` | none | Unicode-normalizes the text first |
| `--line-end-tab` | off | Appends the tab box that marks the end of a text line, as tesstrain does |

### `STEP_3_gen_lstmf_files.py`

For every image that has a `.box` file, this script runs `tesseract <image> <output>/<name> -l <lang> lstm.train`. It then writes a list file with one `.lstmf` path per line. A failed Tesseract run is logged with its error message and makes the script exit with code 1.

| Option | Default | Description |
| --- | --- | --- |
| `--images` | *required* | Folder of line images with `.box` files |
| `-o`, `--output` | *required* | Folder for the `.lstmf` files |
| `--lang` | `hin` | Language or model that Tesseract loads while generating the files |
| `--tessdata-dir` | Tesseract's default | Folder containing `<lang>.traineddata` |
| `--psm` | unset (Tesseract's default) | Page segmentation mode. `13` treats each image as a raw single line, as tesstrain does |
| `--list-file` | `<output>.txt` | List file to write, e.g. `../train_lstmf.txt` |
| `--jobs` | `1` | Number of Tesseract processes to run in parallel |
| `--skip-existing` | off | Doesn't regenerate `.lstmf` files that already exist |

## Training

Once STEP_3 has produced `../train_lstmf.txt` and `../val_lstmf.txt`, follow [TRAIN.md](TRAIN.md) to:

1. extract the LSTM network from a floating-point base model with `combine_tessdata`,
2. fine-tune it with `lstmtraining`, validating on `val_lstmf.txt` as it trains,
3. package a checkpoint as a `.traineddata` model, and
4. evaluate it with `lstmeval`, then compute CER and WER with [`../common-utils/`](../common-utils/README.md).

## Logging and exit codes

All scripts log to stderr with timestamps. Add `-v` for debug output. Every skipped or failed item is logged as a warning or error.

Each script exits with code **1** on invalid input or when it produced nothing. STEP_0A, STEP_0C and STEP_3 also exit with **1** if any single item failed or was skipped. STEP_1 and STEP_2 log skipped items but still exit with **0**, as long as they wrote at least one file. Run any script with `--help` for its full usage.
