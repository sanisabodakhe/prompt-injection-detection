# Prompt Injection Detection

This repository is an experimental pipeline for preparing prompt-injection datasets, training binary text classifiers, and comparing their results. The notebooks progressively explore the data, standardize and split it, construct common train/validation files, then train three model families.

The classification target is:

- `0` — safe / not labelled as a prompt injection
- `1` — prompt injection / attack

This is a research prototype and dataset/model comparison, not a production security boundary. Performance depends on dataset labels and coverage; do not treat a model prediction as a guarantee that a prompt is safe.

## Repository map

| Path | Purpose |
|---|---|
| `data/csv/` | Imported datasets in CSV form, grouped by source dataset |
| `data/processed/` | Cleaned data, per-source splits, combined training/validation data, summaries, and review files |
| `data/embeddings/` | Cached MiniLM prompt embeddings used by the MLP and Random Forest notebooks |
| `notebooks/` | The analysis, preparation, and model-training workflow |
| `runs/` | Saved model artifacts, run settings, logs, metrics, and test predictions |
| `convert_to_csv.py` | Converts CSV, JSON, JSONL, or Parquet files under `data/raw/` to CSV under `data/csv/` |
| `redact_secrets.py` | Replaces strings matching certain API-key patterns in CSVs under `data/` |
| `data/test.py` | Placeholder script; currently only prints `hello` |

## Datasets

Six source folders are present under `data/csv/`. Their columns are standardized by `02_clean_and_split.ipynb` into `text`, `label`, `source_dataset`, and `orig_split`. For SPML, only `User Prompt` is used as the model text; its `System Prompt` is not included in the classifier input.

| Source folder | Raw rows | Input text and label columns | Label handling | Role and retained rows |
|---|---:|---|---|---|
| `deepset` | 662 | `text`, `label` | Existing binary `0`/`1` | Inspected, but all 657 rows remaining after conflict handling are duplicates of higher-priority sources in cross-dataset deduplication. It contributes no final split or model examples. |
| `financial-prompt-injection datset` | 12,208 | `question`, `label` (`category` also appears in its test CSV) | Existing binary `0`/`1` | External test-only dataset. Its retained 8,265 examples are used only for external evaluation, never training or validation. The folder name is spelled `datset` in the repository. |
| `finguard-finance-injection-dataset` | 13,746 | `user_message`, `label` | `SAFE` → `0`, `ATTACK` → `1` | In-domain training, validation, and test data. The raw files also contain fields such as `category`, `agent_type`, `available_tools`, `source`, and `split`; the model pipeline retains the text and label, and records the original split as provenance. |
| `promptsheild` | 43,425 | `prompt`, `label` | Existing binary `0`/`1` | In-domain training, validation, and test data. The repository uses the spelling `promptsheild`. |
| `safeguard` | 10,296 | `text`, `label` | Existing binary `0`/`1` | In-domain training, validation, and test data. |
| `spml_promptinjection` | 16,012 | `User Prompt`, `Prompt injection` | Existing binary `0`/`1` | In-domain training, validation, and test data. `Degree` and `Source` are not model inputs. |

The raw row counts above are summed across the source CSVs. The data-preparation notebook strips blank/short rows, drops label conflicts, removes duplicates within each dataset, then removes duplicate texts across datasets. Its recorded post-cross-dedup counts and class proportions are:

| Source | Rows after cross-dataset deduplication | Positive/injection share | Mean prompt length |
|---|---:|---:|---:|
| `deepset` | 0 | — | — |
| `financial-prompt-injection datset` | 8,265 | 34.0% | 57.4 tokens |
| `finguard-finance-injection-dataset` | 13,510 | 45.4% | 56.4 tokens |
| `promptsheild` | 42,996 | 37.9% | 154.0 tokens |
| `safeguard` | 8,578 | 17.7% | 80.1 tokens |
| `spml_promptinjection` | 15,287 | 77.9% | 113.5 tokens |

The mean lengths are the notebook's sampled estimates, not exact counts for every row. The differing positive rates matter: performance can vary substantially by source and class balance.

### Prepared splits and combined files

The saved per-source splits currently contain:

| Dataset | Train | Validation | Test |
|---|---:|---:|---:|
| Finguard | 10,683 | 1,351 | 1,351 |
| PromptSheild | 33,502 | 4,300 | 4,300 |
| Safeguard | 6,773 | 858 | 858 |
| SPML | 12,222 | 1,529 | 1,529 |
| Financial prompt-injection dataset | — | — | 8,265 |

The modeling files currently on disk are `data/processed/train_mix.csv` (38,676 rows) and `data/processed/val_mix.csv` (8,038 rows). The validation file combines the four in-domain validation sets. The in-domain test sets total 8,038 rows; the external test set has 8,265 rows. The currently saved mix does not exactly equal the sum of all per-source train splits, so use the actual mix CSVs as the authoritative inputs for reproducing the saved runs.

The financial dataset's original train and test files are pooled during cleaning, then assigned wholly to the external test set. Finguard's original train/test distinction is recorded, but the notebook's default policy creates new stratified random splits after pooling rather than preserving the original partition.

## Notebook guide

Run the preparation notebooks in order before training a model. Each notebook is intended to be run top-to-bottom.

### `01_dataset_analysis.ipynb` — inspect imported datasets

Loads and concatenates CSVs within each dataset folder, then:

1. Prints each dataset's dimensions and sample rows.
2. Reports missing values and exact duplicate rows.
3. Finds label/injection columns and displays their class counts.
4. Measures text length and plots label-count bar charts.

This is an exploratory notebook; it does not clean or save model splits. It currently uses an absolute `D:\prompt-injection-detection\data\csv` path that must be changed if the repository is elsewhere.

### `02_clean_and_split.ipynb` — standardize, deduplicate, review, and split

This is the main data-preparation step:

1. Loads every CSV under `data/csv/` while preserving the original file/split name.
2. Maps each dataset's text and label columns into a common schema. It maps Finguard's string labels to `0`/`1`.
3. Drops rows with missing text/labels and texts shorter than three characters. It trims text but otherwise preserves the prompt; a separate comparison key applies Unicode NFKC normalization, lowercasing, and whitespace normalization.
4. Saves texts that have conflicting labels to `data/processed/review/label_conflicts.csv`, then removes them. It removes duplicates within each dataset and across datasets. Cross-dataset priority is Finguard, Safeguard, PromptSheild, SPML, DeepSet, then the external financial dataset; the first source keeps a duplicate.
5. Writes a stratified 80/10/10 train/validation/test split for each in-domain source, using seed 42. The financial dataset is test-only. It also removes from training rows with TF-IDF bigram cosine similarity of at least 0.95 to a validation or test text.
6. Prints a small label spot-check and writes up to 20 sampled examples per source/class to `review/label_spotcheck.csv` for human review.
7. Estimates token lengths (ModernBERT tokenizer if available, otherwise approximate word counts) and writes per-source split CSVs and summary counts.

The notebook writes `clean_all.csv`, per-source CSVs under `data/processed/splits/`, and review outputs. Its `BASE` and `OUT` settings also currently use absolute `D:\...` paths.

### `03_finalize_data.ipynb` — build the model input mix and summaries

Reads the per-source splits and creates the combined model inputs:

1. Builds `train_mix.csv` from the full Finguard and Safeguard train splits, plus sampled PromptSheild and SPML rows. The configured target shares are 40% PromptSheild and 15% SPML, subject to the source rows available.
2. Combines all four in-domain validation splits into `val_mix.csv`.
3. Checks normalized text keys for train/validation/test overlap.
4. Prints Finguard's `source` distribution and its relationship to labels.
5. Rebuilds `dataset_summary.csv` and `splits_summary.csv`.

The notebook expects `data/processed/clean_all.csv` from notebook 02 when it builds `dataset_summary.csv`. That file is not present in the checked-in processed-file listing; if running notebook 03 fails at that step, rerun notebook 02 first. Its `P` and `BASE` settings also use absolute `D:\...` paths.

### `04_approach3_random_forest.ipynb` — MiniLM embeddings + Random Forest

Encodes each prompt into a normalized 384-dimensional vector using `sentence-transformers/all-MiniLM-L6-v2`, then trains a Random Forest classifier on those vectors. For long prompts, preprocessing keeps the first 64 tokens and the tail within a 256-token budget. Embeddings are cached under `data/embeddings/` so notebook 05 can reuse them.

The notebook tests four combinations of tree depth (`None` or `30`) and minimum leaf size (`1` or `3`), with 300 trees in a full run. It chooses the configuration by validation F1, then evaluates the selected model on each test set once. It saves the classifier, per-row predictions/probabilities, test metrics, and run metadata under `runs/approach3_randomforest_seed42/`.

### `05_approach2_neural_network.ipynb` — MiniLM embeddings + MLP

Uses the same MiniLM embeddings, token truncation, train/validation/test files, and cached embeddings as notebook 04. This makes the comparison with the Random Forest primarily a comparison of classifiers.

The MLP maps the 384-dimensional vector through fully connected layers with ReLU and dropout to two class outputs. It tries hidden-layer sizes `(256, 128)` and `(512, 256)`, each with dropout `0.1` or `0.3`. It trains with AdamW, selects the best epoch/configuration by validation F1, and stops a configuration early after five epochs without improvement (up to 40 epochs in a full run). It saves `mlp.pt`, predictions, metrics, and run metadata under `runs/approach2_mlp_seed42/`.

### `06_approach1_transformer_8gb.ipynb` — transformer fine-tuning

Fine-tunes a pretrained sequence classifier on the raw prompt tokens rather than fixed sentence embeddings. It supports `answerdotai/ModernBERT-base` and `microsoft/deberta-v3-base`; `MODEL` selects one. Long prompts keep the first 64 tokens and the tail within a maximum length of 256.

The notebook checks that PyTorch can see a CUDA GPU, tokenizes the common train/validation/test files, trains for up to three epochs with learning rate `2e-5`, batch size 8 and gradient accumulation 2 (effective batch size 16), and selects/saves the best validation-F1 checkpoint. Input embeddings are frozen by default. It records GPU memory/time, writes test predictions and metrics, and stores the best model under a run-specific folder. The first run downloads model/tokenizer files and therefore needs network access.

### `06_approach1_transformer_8gb_v2.ipynb` — transformer variant

This is a variant of the previous transformer notebook, not a separate numbered approach. It adds full-precision model weights and a non-finite-loss guard for training stability. Its current defaults are `MODEL = "deberta"` and `SMOKE = True`, unlike the other notebook's `MODEL = "modernbert"` and `SMOKE = False`. Set the desired model and disable smoke mode for a full run; restart the kernel between model runs.

## Saved experiment results

The repository includes full seed-42 results for ModernBERT, the MLP, and the Random Forest, plus smoke runs. The following F1 values are read from the saved run metadata and test metrics; test scores are not used to select the model.

| Run | Best validation F1 | Combined in-domain test F1 | External test F1 |
|---|---:|---:|---:|
| ModernBERT (`approach1_modernbert_seed42`) | 0.9923 | 0.9936 | 0.9804 |
| MiniLM + MLP (`approach2_mlp_seed42`) | 0.9191 | 0.9167 | 0.9188 |
| MiniLM + Random Forest (`approach3_randomforest_seed42`) | 0.8219 | 0.8216 | 0.8591 |
| DeBERTa smoke run (`approach1_deberta_seed42_smoke`) | 0.0000 | 0.0000 | 0.0000 |

The DeBERTa entry is a 1-epoch, 100-example-per-test smoke run and predicted every example as class `0`; it is a pipeline check, not a meaningful model comparison. ModernBERT's saved full run uses 3 epochs and reports a 0.9923 best validation F1. These are recorded experiment results, not independent replications; use multiple seeds and check dataset provenance/overlap before drawing broader conclusions.

Each run folder may contain:

- `run_info.json` — model/configuration, best validation score, timing, and hardware metadata
- `test_metrics.csv` — metrics by test dataset, including combined in-domain metrics
- `predictions/` — true labels, predicted labels, and injection probabilities
- a model artifact such as `best/`, `mlp.pt`, or `random_forest.joblib`
- `train_log.txt` for transformer runs

Metrics include accuracy, precision, recall, F1, false-positive rate, and confusion-matrix counts. Because class balance and source domain differ, compare the per-source results as well as the combined score.

## Running the project

1. Use a Python environment with Jupyter and the packages imported by the notebooks. The notebooks install their own core packages in their setup cells: pandas, NumPy, scikit-learn, Matplotlib, `sentence-transformers`, PyTorch, Transformers (the transformer notebook requests `transformers>=4.48`), SentencePiece, Protocol Buffers, and Joblib as applicable.
2. Open the repository as a workspace and run notebooks 01–03 in order. Update the `D:\prompt-injection-detection\...` paths in notebooks 01–03 to your local repository path.
3. Run one of notebooks 04, 05, or 06 for model training. The model notebooks derive the project root from the current working directory; run from the project root or `notebooks/`.
4. For notebook 06, use a CUDA-enabled PyTorch build and a compatible NVIDIA GPU. Begin with a smoke run, then set `SMOKE = False` for a full training run.
5. Inspect the generated `run_info.json`, `test_metrics.csv`, and predictions in the corresponding `runs/` folder.

`convert_to_csv.py` is only needed when the original files are placed under `data/raw/`; that directory is not part of the current checked-in layout. `redact_secrets.py` overwrites matching CSV contents in place, so make a backup before using it on data you need to preserve.

## Notes and limitations

- The notebooks use fixed seeds (`42`) for their default splits and model runs, but this alone does not establish robustness.
- Label meanings and quality come from the source datasets. The spot-check file is a prompt for manual review; the notebook does not automatically verify labels.
- Deduplication normalizes case, Unicode form, and whitespace for comparison, so it can treat differently formatted versions as the same text.
- Near-duplicate removal uses a TF-IDF cosine threshold and only removes matching rows from training; it is a heuristic.
- Test splits are intended for final evaluation. Do not tune model settings against them.
- Some generated files and run artifacts are already present, and summary counts may become stale if the source CSVs or preparation settings change. Rerun the preparation notebooks when changing inputs.
