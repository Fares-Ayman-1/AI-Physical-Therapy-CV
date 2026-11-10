# Models

This folder holds the trained models of the project: the notebooks that build them, their results and a
model card for each final model. The training data comes from the data pipeline (`data_pipeline/`,
output in `data/interim/`).

## Layout

| Folder / file | What goes in it | In git? |
|---|---|---|
| `notebooks/` | one notebook per step, e.g. `00_data_check`, `01a_quality_trees`, `01b_quality_cnn` | yes |
| `reports/` | results tables, plots, confusion matrices | yes |
| `cards/` | one model card per final model | yes |
| `experiment_log.csv` | one row per training run | yes |
| `artifacts/` | saved models, `.onnx` files, normalisation files | no |
| `requirements.txt` | the libraries the notebooks use, with versions | yes |

## Setup

1. Get the data and run the pipeline first (see the main `README.md` and `data_pipeline/README.md`).
   The notebooks read `data/interim/7_split/` and `data/interim/6_features/`.
2. Install the libraries:

   ```bash
   python -m pip install -r models/requirements.txt
   ```

3. Start Jupyter **from the project root**, so `import data_pipeline` works:

   ```bash
   python -m jupyter lab
   ```

   Inside a notebook in `models/notebooks/`, add the project root to the path if the import fails:

   ```python
   import sys, pathlib
   sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))
   ```

## Loading the data

| What | How |
|---|---|
| Labelled reps with features (one row per sample and camera view) | `data_pipeline.split.training_table("rep_labelled")` |
| All usable reps, labelled or not | `training_table("rep_unlabelled")` |
| Scored sets (KIMORE, MobiPhysio) | `training_table("set_score")` |
| Frame-by-frame features `[T, 24]` | `data/interim/6_features/<dataset>/frames.pkl` |
| Joints `[T, 13, 2]` | `data_pipeline.recording.load_dataset("<dataset>", "4_reps")` |
| People, groups, folds | `data/interim/7_split/people.csv` |

Sizes checked on 10 Nov 2026: `rep_labelled` 12,065 rows, `rep_unlabelled` 15,449 rows, `set_score` 409
sets. The `fold` column is 0–4 for training people and empty for test people.

## Rules

- The split is by person and is already made (`split` and `fold` columns). Never split by rows.
- Make every choice on the 5 folds of the training people. Use the test people (`split == "test"`) once,
  at the end, for the final numbers.
- Fit scaling and imputation on the training folds only, inside each fold.
- When measuring, count each repetition once: one camera view per sample, and not the ExeCheck mirror
  copies (`m` prefix).
- Never use `dataset`, `subject`, ids, `split`, `fold` or any label column as a model input.
- Log every run in `experiment_log.csv`.
- Models trained on KERAAL inherit its non-commercial licence (CC BY-NC-SA).

## Experiment log columns

| Column | Example |
|---|---|
| `date` | 2026-11-12 |
| `model_step` | A-3 LightGBM |
| `data` | rep_labelled, all datasets, both views |
| `inputs` | 184 summaries + exercise |
| `settings` | num_leaves 31, learning_rate 0.05 |
| `cv_score_mean_sd` | F1 0.81 ± 0.04 |
| `per_dataset` | UI-PRMD 0.86; IRDS 0.74 |
| `notes` | what changed and what was learned |
