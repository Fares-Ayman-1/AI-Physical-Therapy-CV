# Models

The trained models of the project, built in phases on top of the data pipeline (`data_pipeline/`, output
in `data/interim/`). Every phase is a command that trains, measures and writes a report, so every number
can be rebuilt.

## Phases

| Phase | What | Command | Status |
|---|---|---|---|
| 1 | **Foundations**: the training tables, exercise families, the measured row of every repetition, person-grouped folds, metrics, experiment log, dummy baselines | `python -m models.foundations` | approved 2026-11-12 |
| 2 | **Model A, classic ladder**: the app's rules as baseline, logistic regression, random forest, LightGBM / XGBoost (tuned), one shared model vs one per exercise, SHAP | `python -m models.quality.classic` | approved 2026-11-12 |
| 3 | **Model B, classic ladder**: 2-second windows, baselines, logistic regression, trees, the dataset-shortcut check, the look-alike check | `python -m models.recognition.classic` | approved 2026-11-13 |
| 4 | **Deep models for A and B**: 1D-CNN / TCN and GRU on the frame sequences, augmentation, ensemble, calibration, threshold per exercise | `python -m models.quality.deep`, `python -m models.recognition.deep` | approved 2026-11-13 |
| 5 | **Model E (simple) and export** (milestone M2, 22 Nov): Mahalanobis / Isolation Forest / k-NN movement confidence, tracking-failure test reps, the confidence mapping and the session alert test; ONNX export of A, B and E, checked against the Python models and onnxruntime-web, and timed | `python -m models.confidence.simple`, then `python -m models.export.bundle [--web <node_modules>]` | approved 2026-11-13 |
| 6 | **Advanced A and B**: ST-GCN, a small Transformer, pre-training on unlabelled repetitions (masked frames), ensemble with the chosen tree model | `python -m models.quality.advanced`, `python -m models.recognition.advanced` (`--reuse-tuning` resumes from the saved steps) | approved 2026-11-27 |
| 7 | **Model D**: KIMORE clinical score, and a check of the app's session-score formula | `python -m models.clinical.score` | approved 2026-11-27 |
| 8 | **Model C1**: KERAAL error types (research), leave-one-person-out; also the 4-class version (correct + 3 codes). C2 needs the team's own mistake videos | `python -m models.mistakes.keraal` | approved 2026-11-28 |
| 9 | **Model E (advanced) and F**: sequence autoencoder and model A's learned space for the confidence; movement phases (F1) and mistake timing on KERAAL (F2, research) | `python -m models.confidence.advanced`, `python -m models.phases.phases`, `python -m models.phases.timing` | approved 2026-11-28 |
| 10 | **Final results**: the one test on the test people, external test on MobiPhysio, leave-one-dataset-out check, model cards | `python -m models.final.test` (`--report-only` rebuilds the report from the saved predictions) | approved 2026-11-28 |
| 11 | **Into the app**: export of B-5a and E-4b (bundle models-2026-11-28), checked against Python and in onnxruntime-web; on the web-app branch they run once per finished rep for the physiotherapist's report only (no patient warning, the alert stays off), with the TypeScript inputs checked against Python | `python -m models.export.advanced --web <node_modules>`, `python -m models.export.parity_inputs <parity.json> <out.json>` | approved 2026-11-28; model D added 2026-12-03 (therapist only), waiting for review |

The plan behind every phase (data, settings, targets) is the model guide in `docs/models/`.

## Layout

| Path | What | In git? |
|---|---|---|
| `common/data.py` | the training tables with the added columns (below), the allowed model inputs | yes |
| `common/cv.py` | person-grouped cross-validation, out-of-fold predictions, the ladder rule | yes |
| `common/metrics.py` | every metric in one place | yes |
| `common/explog.py` | the experiment log | yes |
| `common/prep.py` | preparing the summary features (imputation, scaling, one-hot) and the training weights | yes |
| `common/tabular.py` | the classic models (logistic regression, random forest, LightGBM, XGBoost), their search spaces and the Optuna tuning | yes |
| `foundations.py` | phase 1 | yes |
| `quality/rules.py` | model A step 0: the app's mistake rules applied to the datasets | yes |
| `quality/classic.py` | phase 2: model A's classic ladder | yes |
| `recognition/windows.py` | model B's 2-second windows (centre + 2 random per rep) and their summaries | yes |
| `recognition/classic.py` | phase 3: model B's classic ladder, the dataset-shortcut and look-alike checks | yes |
| `common/calibrate.py` | ensembles, calibration (isotonic / sigmoid / temperature) and thresholds per exercise, all cross-fitted | yes |
| `deep/` | frame sequences (32 channels), GPU augmentation, the TCN and GRU networks, the trainer, one deep ladder step | yes |
| `deep/joints.py` | phase 6: joint sequences (13 joints: x, y, speeds, "not seen"; 65 channels) and the skeleton graph | yes |
| `deep/pretrain.py` | phase 6: pre-training a network body by predicting hidden frames of unlabelled reps | yes |
| `deep/advanced.py` | phase 6: the shared ladder for A and B (ST-GCN, Transformer, pre-training, ensemble, calibration, final model) | yes |
| `quality/advanced.py`, `recognition/advanced.py` | phase 6 for model A and model B | yes |
| `clinical/sets.py` | phase 7: one row per scored KIMORE set, set features from its reps | yes |
| `clinical/mil.py` | phase 7: the multiple-instance model (rep encoder + attention over the set's reps) | yes |
| `clinical/score_check.py` | phase 7, D2: the app's session-score formula against KIMORE's clinical score | yes |
| `clinical/score.py` | phase 7: model D's ladder, the D2 check and the report | yes |
| `mistakes/table.py` | phase 8: KERAAL reps with a verified error code, their group (1A / 2A / 3) | yes |
| `mistakes/lopo.py` | phase 8: leave-one-person-out, pooled macro F1, the ladder rule with person bootstraps | yes |
| `mistakes/cnn.py` | phase 8: the 1D-CNN step (one model for the 3 KERAAL exercises) | yes |
| `mistakes/keraal.py` | phase 8: model C1's ladder, the 4-class check and the report | yes |
| `quality/deep.py` | phase 4 for model A: deep models, ensemble, calibration, thresholds | yes |
| `recognition/deep.py` | phase 4 for model B: deep models on 2-second windows, ensemble, temperature scaling | yes |
| `confidence/failures.py` | model E's tracking-failure test reps (made from the reps' joints, cached; their frame sequences for phase 9) | yes |
| `confidence/detectors.py` | model E's detectors (Mahalanobis + residual, Isolation Forest, k-NN) and the score-to-confidence mapping | yes |
| `confidence/simple.py` | phase 5, part 1: model E's ladder, confidence mapping and session alert tests | yes |
| `confidence/sequence.py` | phase 9: model E's sequence autoencoder and model A's learned space (embeddings) | yes |
| `confidence/advanced.py` | phase 9, part 1: model E's advanced ladder (steps 3 and 4) against phase 5's detector | yes |
| `phases/labels.py` | phase 9: model F1's rule phase labels from the main angle, borders and phase changes | yes |
| `phases/framenets.py` | phase 9: causal per-frame TCN and GRU, their noise, training and prediction | yes |
| `phases/phases.py` | phase 9, part 2: model F1 (movement phases), the clean and noisy tests | yes |
| `phases/timing.py` | phase 9, part 3: model F2 (mistake timing on KERAAL spans), leave-one-person-out | yes |
| `final/load.py` | phase 10: the final models as saved, and their predictions (test sequences made without the training caches) | yes |
| `final/test.py` | phase 10: the one test on the test people, MobiPhysio, leave-one-dataset-out, the report | yes |
| `final/cards.py` | phase 10: writes the model cards | yes |
| `export/advanced.py` | phase 11: B-5a and E-4b as ONNX (torch wrappers holding the whole chosen computation), the checks, bundle models-2026-11-28 | yes |
| `export/web_check_multi.mjs` | phase 11: runs the multi-input files with onnxruntime-web (Node) | yes |
| `export/parity_inputs.py` | phase 11: the app's test data for models B's and E's inputs | yes |
| `export/clinical.py` | 3 Dec: model D as ONNX (ONNX-ML opset 3 TreeEnsembleRegressor: onnxruntime 1.22 sums this model wrongly with the opset-5 TreeEnsemble), its checks and the app's parity fixture (`--fixture`) | yes |
| `reports/depi/` | the sources of DEPI part 5 and the part 3 addendum (the submission itself is not in git) | yes |
| `own_recordings/` | the recording kit for the team's phone videos (models C2 and E on phone video) | yes |
| `cards/` | one model card per final model (A, B, C1, D, E) | yes |
| `export/` | phase 5, part 2: exact LightGBM -> ONNX copy (`trees.py`), the graphs of A, B and E (`graphs.py`), the bundle with its checks (`bundle.py`), the onnxruntime-web check (`web_check.mjs`) | yes |
| `tests/` | tests of the shared code and every phase | yes |
| `reports/` | one report per phase (`phase1_foundations.md`, …) | yes |
| `cards/` | one model card per final model | yes |
| `notebooks/` | notebooks that show results (optional; the phases are commands) | yes |
| `experiment_log.csv` | one row per model step; running a step again replaces its row | yes |
| `artifacts/` | saved models, `.onnx` files, out-of-fold predictions | no |

## Setup

1. Get the data and run the pipeline first (see the main `README.md` and `data_pipeline/README.md`).
2. Install the libraries:

   ```bash
   python -m pip install -r models/requirements.txt
   ```

3. Run everything from the project root, so `data_pipeline` and `models` import:

   ```bash
   python -m models.foundations
   python -m pytest models/tests
   backend/.venv/Scripts/ruff check models
   ```

## The tables

| What | How |
|---|---|
| Model A: labelled reps (one row per rep and camera view) | `models.common.data.quality_table()` |
| Model B: every usable rep, labelled or not | `models.common.data.recognition_table()` |
| Scored sets (KIMORE, MobiPhysio) | `data_pipeline.split.training_table("set_score")` |
| Frame-by-frame features `[T, 24]` | `data/interim/6_features/<dataset>/frames.pkl` |
| Joints `[T, 13, 2]` | `data_pipeline.recording.load_dataset("<dataset>", "4_reps")` |

Columns added to the pipeline's tables:

| Column | Meaning |
|---|---|
| `family` | the app exercise: `squat`, `sit_to_stand`, `shoulder_abduction`, `shoulder_flexion`, `elbow_flexion`, `knee_extension` (ExeCheck leg extension as a stand-in), or `other` |
| `lookalike` | almost an app exercise but not it (IRDS shoulder forward elevation, UI-PRMD scaption, KIMORE lifting of the arms, ExeCheck side-step squat); model B leaves them out |
| `cam` | the camera view as the app knows it: `front`, `side`, `unknown` (KERAAL) |
| `is_mirror` | an ExeCheck left/right mirror copy |
| `measured` | the one row per repetition that counts when measuring: the app's camera view for that exercise (front for exercises the app does not have), never a mirror copy |
| `incorrect` | model A's target: 1 = incorrect, 0 = correct |

## Rules

- The split is by person and is already made (`split` and `fold` columns). Never split by rows.
- Every choice is made on the 5 folds of the training people (`models.common.cv.cross_validate`). The
  test people (`split == "test"`) are used once, at the end, for the final numbers.
- Scaling, imputation and thresholds are fitted inside each fold, on the training rows only.
- Training uses every row (both views, mirror copies); measuring uses the `measured` rows only.
- Model inputs come from an allow-list (`check_inputs`): the 184 summary features, `n_frames`,
  `duration_s`, `family`, `cam`. Never the dataset, the person, ids or any label column.
- A step is kept only if it beats the step below it: higher mean, better in at least 4 of 5 folds, and not
  more than 0.03 worse on any dataset (`models.common.cv.beats`). A dataset on which both models are at
  chance (pooled ROC-AUC below 0.55) is not judged: there is nothing to lose there, only noise (agreed on
  12 Nov 2026, see the phase 2 report).
- Models trained on KERAAL inherit its non-commercial licence (CC BY-NC-SA).
