# Fine-Tuning Tesseract 5

This guide fine-tunes a Tesseract 5 model on the `.lstmf` files produced by STEP_0C–STEP_3. Make sure you have [run those steps](README.md#quick-start) first.

## Prerequisites

- **Training tools.** `lstmtraining`, `lstmeval` and `combine_tessdata` must be on your `PATH`. Package-manager installs usually include them, and `lstmtraining --version` checks that they work.
- **A floating-point base model.** Fine-tuning needs a model from [`tessdata_best`](https://github.com/tesseract-ocr/tessdata_best), or another floating-point model such as `san_iitb`. The integer `tessdata_fast` models that package managers install cannot be fine-tuned.
- **List files from STEP_3.** You need `../train_lstmf.txt` and `../val_lstmf.txt`. Each one lists one `.lstmf` path per line.

> **List files vs. annotation files.** `--train_listfile` and `--eval_listfile` take the `*_lstmf.txt` list files from STEP_3. Passing the `train.txt` / `val.txt` annotation files instead fails, because they hold image paths and text, not `.lstmf` paths.

## Setup

Run all commands from this folder (`scripts/Train-Tesseract-5/train-scripts`) and set these once:

```bash
TESSDATA=/path/to/tessdata_best   # folder that contains $BASE.traineddata
BASE=san_iitb                     # base model to fine-tune, without .traineddata
MODEL=san_finetuned               # name for the fine-tuned model
ITERATIONS=400

mkdir -p lstm_model checkpoints
```

## 1. Extract the LSTM network from the base model

```bash
combine_tessdata -e "$TESSDATA/$BASE.traineddata" "lstm_model/$BASE.lstm"
```

`-e` extracts the single component named by the output file's extension. Don't use `-u` here: it unpacks every component, using the last argument as a filename prefix, so `-u … lstm_model/x.lstm` writes `lstm_model/x.lstm.lstm` and seven other files.

## 2. Fine-tune

```bash
lstmtraining \
    --model_output "checkpoints/$MODEL" \
    --continue_from "lstm_model/$BASE.lstm" \
    --traineddata "$TESSDATA/$BASE.traineddata" \
    --train_listfile ../train_lstmf.txt \
    --eval_listfile ../val_lstmf.txt \
    --max_iterations "$ITERATIONS"
```

- `--continue_from` and `--traineddata` must come from the **same** base model. A mismatch fails or produces garbage.
- `--eval_listfile` makes training report its validation error as it goes, so you can see when it starts overfitting.
- Checkpoints are written to `checkpoints/`. The latest is `checkpoints/$MODEL_checkpoint`, and the best ones are named `$MODEL_<error>_<iteration>.checkpoint`.

## 3. Package the model

```bash
lstmtraining --stop_training \
    --continue_from "checkpoints/${MODEL}_checkpoint" \
    --traineddata "$TESSDATA/$BASE.traineddata" \
    --model_output "$MODEL.traineddata"
```

To package a particular checkpoint instead of the latest, pass it to `--continue_from`. `--traineddata` is always the **base** model's file.

## 4. Evaluate

Quick check with Tesseract's own evaluator, on the validation set:

```bash
lstmeval \
    --model "checkpoints/${MODEL}_checkpoint" \
    --traineddata "$TESSDATA/$BASE.traineddata" \
    --eval_listfile ../val_lstmf.txt
```

Use `val_lstmf.txt` here, never `train_lstmf.txt`: a score on the training data says nothing about how the model handles unseen lines.

For CER and WER that you can compare with other models, run the packaged `$MODEL.traineddata` through the evaluation pipeline in [`../common-utils/`](../common-utils/README.md). Pass `--tessdata-dir` the folder that contains `$MODEL.traineddata`, and `-l` its name, `$MODEL`.
