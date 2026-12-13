# AnciDev
AnciDev: A Dataset for High-Accuracy Handwritten Text Recognition of Ancient Devanagari Manuscripts

[![Paper Status](https://img.shields.io/badge/Paper-Accepted_(_AACL_BHASHA_2026_)-success)](https://aclanthology.org/2025.bhasha-1.8.pdf)

## [![Hugging Face Dataset](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Dataset-yellow)](https://huggingface.co/datasets/vriti31/AnciDev)

## Overview

AnciDev is a handwritten text recognition (HTR) dataset of **3,000 transcribed text lines from 500 pages** of ancient Devanagari manuscripts. This repository contains the [paper](paper.pdf) and the scripts used to build the line-level dataset from page images, fine-tune Tesseract 5 on it, and measure the Character Error Rate (CER) and Word Error Rate (WER) of the resulting model.

## Repository structure

```
AnciDev/
├── paper.pdf                          camera-ready paper
├── requirements.txt                   Python dependencies for all scripts
└── scripts/
    ├── Line-Segmentation-Pipeline/    page images → line images + train/val splits
    └── Train-Tesseract-5/
        ├── train-scripts/             train/val splits → .lstmf files; TRAIN.md for fine-tuning
        └── common-utils/              OCR evaluation: CER / WER
```

## Workflow

```
page images ─► Line-Segmentation-Pipeline ─► line images + train.txt / val.txt
                                                         │
                       Train-Tesseract-5/train-scripts ◄─┘  ─► .lstmf files ─► fine-tuned .traineddata
                                                                                       │
                       Train-Tesseract-5/common-utils  ◄───────────────────────────────┘  ─► CER / WER
```

1. **[Line-Segmentation-Pipeline](scripts/Line-Segmentation-Pipeline/README.md)** segments each page image into line images, pairs every line with its transcription (`line_level_images.py`), and builds reproducible train/val splits (`train_test.py`).
2. **[train-scripts](scripts/Train-Tesseract-5/train-scripts/README.md)** turns the splits into Tesseract training data (STEP_0C–STEP_3), and [TRAIN.md](scripts/Train-Tesseract-5/train-scripts/TRAIN.md) covers fine-tuning, packaging and validating the model.
3. **[common-utils](scripts/Train-Tesseract-5/common-utils/README.md)** runs the model on the validation lines, pairs each prediction with its ground truth, and reports corpus-level CER and WER (`calculate_cer_wer.py`).

## Getting started

```bash
git clone <this repository> && cd AnciDev
python -m venv .venv && source .venv/bin/activate   # Python 3.10+
pip install -r requirements.txt
```

- Download the dataset from the [Google Drive link](https://drive.google.com/drive/folders/1wOqHgSUPieIoBwQ1ACn6ixpOxBuVo3T6?usp=sharing) into `manuscript_dataset/`. `.gitignore` already excludes that folder.
- The Tesseract stages also need [Tesseract 5](https://tesseract-ocr.github.io/tessdoc/Installation.html) with its training tools (`lstmtraining`, `lstmeval`, `combine_tessdata`).
- Every script supports `--help`. Each folder's README documents its options, input formats and exit codes.

## Code Setup
For training the CNN-RNN and Attention-OCR models, refer [here](https://github.com/ihdia/sanskrit-ocr)

## Citation

If you use this code or find our work helpful, please cite our paper:

```bibtex
@inproceedings{sharma-etal-2025-ancidev,
    title = "{A}nci{D}ev: A Dataset for High-Accuracy Handwritten Text Recognition of {A}ncient {D}evanagari Manuscripts",
    author = "Sharma, Vriti  and
      Verma, Rajat  and
      Saluja, Rohit",
    editor = "Bhattacharya, Arnab  and
      Goyal, Pawan  and
      Ghosh, Saptarshi  and
      Ghosh, Kripabandhu",
    booktitle = "Proceedings of the 1st Workshop on Benchmarks, Harmonization, Annotation, and Standardization for Human-Centric AI in Indian Languages (BHASHA 2025)",
    month = dec,
    year = "2025",
    address = "Mumbai, India",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2025.bhasha-1.8/",
    doi = "10.18653/v1/2025.bhasha-1.8",
    pages = "91--101",
    ISBN = "979-8-89176-313-5",
    abstract = "The digital preservation and accessibility of historical documents require accurate and scalable Handwritten Text Recognition (HTR). However, progress in this field is significantly hampered for low-resource scripts, such as ancient forms of the scripts used in historical manuscripts, due to the scarcity of high-quality, transcribed training data. We address this critical gap by introducing the \textbf{AnciDev} Dataset, a novel, publicly available resource comprising 3,000 transcribed text lines sourced from 500 pages of different ancient Devanagari manuscripts. To validate the utility of this new resource, we systematically evaluate and fine-tune several HTR models on the \textbf{AnciDev} Dataset. Our experiments demonstrate a significant performance uplift across all fine-tuned models, with the best-performing architecture achieving a substantial reduction in Character Error Rate (CER), confirming the dataset{'}s efficacy in addressing the unique complexities of ancient handwriting. This work not only provides a crucial, well-curated dataset to the research community but also sets a new, reproducible state-of-the-art for the HTR of historical Devanagari, advancing the effort to digitally preserve India{'}s documentary heritage."
}
```


