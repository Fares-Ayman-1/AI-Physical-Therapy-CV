# Phase 4 (MODEL A, DEEP MODELS, ENSEMBLE, CALIBRATION) report

Made by `python -m models.quality.deep` in 2 minutes on cuda.

The deep models read the whole repetition resampled to 64 frames: 8 joint angles, 8 trunk and body-line values, the 8 angle speeds and 8 "angle not visible" masks, plus the duration, the exercise and the camera view. They train on 3 of the 4 training folds and stop early on the 4th (other people); every number below is measured on the 5th, as before, with the 3 seeds' probabilities averaged.

## The ladder

| step                                   | F1            | precision     | recall        | PR-AUC        | balanced accuracy   | Brier         | verdict                                                                                                                                                                                                   |
|:---------------------------------------|:--------------|:--------------|:--------------|:--------------|:--------------------|:--------------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| A-2d phase 2 (LightGBM + per-exercise) | 0.761 ± 0.037 | 0.747 ± 0.044 | 0.778 ± 0.061 | 0.821 ± 0.056 | 0.817 ± 0.027       | 0.134 ± 0.019 | the model to beat (phase 2)                                                                                                                                                                               |
| A-3a 1D-CNN (TCN)                      | 0.704 ± 0.031 | 0.651 ± 0.040 | 0.768 ± 0.036 | 0.739 ± 0.044 | 0.770 ± 0.034       | 0.155 ± 0.020 | not kept vs A-2d phase 2 (LightGBM + per-exercise): mean 0.704 vs 0.761, wins 0/5 folds, worse on execheck -0.090, irds -0.139, uiprmd -0.056; not judged on keraal (both at chance: ROC-AUC 0.55 / 0.50) |
| A-3b bidirectional GRU                 | 0.699 ± 0.010 | 0.638 ± 0.046 | 0.782 ± 0.069 | 0.717 ± 0.033 | 0.764 ± 0.037       | 0.160 ± 0.017 | not kept vs A-2d phase 2 (LightGBM + per-exercise): mean 0.699 vs 0.761, wins 1/5 folds, worse on execheck -0.080, irds -0.117, uiprmd -0.085                                                             |
| A-5a ensemble (phase 2 + 1D-CNN (TCN)) | 0.759 ± 0.043 | 0.736 ± 0.048 | 0.787 ± 0.064 | 0.806 ± 0.054 | 0.816 ± 0.033       | 0.125 ± 0.017 | not kept vs A-2d phase 2 (LightGBM + per-exercise): mean 0.759 vs 0.761, wins 3/5 folds; not judged on keraal (both at chance: ROC-AUC 0.52 / 0.50)                                                       |

**Chosen: A-2d phase 2 (LightGBM + per-exercise).**

## Per dataset (chosen model, threshold 0.5)

| group    |    n | f1            | precision     | recall        | pr_auc        | bal_acc       |
|:---------|-----:|:--------------|:--------------|:--------------|:--------------|:--------------|
| all      | 4499 | 0.761 ± 0.037 | 0.747 ± 0.044 | 0.778 ± 0.061 | 0.821 ± 0.056 | 0.817 ± 0.027 |
| execheck |  597 | 0.865 ± 0.031 | 0.870 ± 0.080 | 0.868 ± 0.064 | 0.948 ± 0.031 | 0.863 ± 0.036 |
| irds     | 1977 | 0.668 ± 0.107 | 0.736 ± 0.097 | 0.637 ± 0.168 | 0.765 ± 0.101 | 0.796 ± 0.074 |
| keraal   |  337 | 0.604 ± 0.265 | 0.576 ± 0.258 | 0.651 ± 0.306 | 0.699 ± 0.211 | 0.454 ± 0.201 |
| uiprmd   | 1588 | 0.779 ± 0.029 | 0.741 ± 0.058 | 0.828 ± 0.055 | 0.853 ± 0.030 | 0.766 ± 0.041 |

## Per app exercise (chosen model, threshold 0.5)

| group              |    n | f1            | precision     | recall        | pr_auc        | bal_acc       |
|:-------------------|-----:|:--------------|:--------------|:--------------|:--------------|:--------------|
| all                | 4499 | 0.761 ± 0.037 | 0.747 ± 0.044 | 0.778 ± 0.061 | 0.821 ± 0.056 | 0.817 ± 0.027 |
| elbow_flexion      |  428 | 0.536 ± 0.303 | 0.629 ± 0.412 | 0.557 ± 0.393 | 0.726 ± 0.290 | 0.765 ± 0.184 |
| knee_extension     |   60 | 0.915 ± 0.118 | 0.860 ± 0.184 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.890 ± 0.167 |
| other              | 2433 | 0.739 ± 0.056 | 0.707 ± 0.056 | 0.777 ± 0.073 | 0.791 ± 0.080 | 0.777 ± 0.047 |
| shoulder_abduction |  625 | 0.762 ± 0.134 | 0.843 ± 0.160 | 0.697 ± 0.118 | 0.865 ± 0.112 | 0.824 ± 0.087 |
| shoulder_flexion   |  573 | 0.831 ± 0.104 | 0.826 ± 0.102 | 0.844 ± 0.144 | 0.912 ± 0.085 | 0.883 ± 0.067 |
| sit_to_stand       |  160 | 0.896 ± 0.069 | 0.924 ± 0.080 | 0.880 ± 0.115 | 0.968 ± 0.026 | 0.900 ± 0.064 |
| squat              |  220 | 0.773 ± 0.106 | 0.845 ± 0.222 | 0.772 ± 0.178 | 0.884 ± 0.104 | 0.766 ± 0.144 |

## Calibration

The quality score shown to a therapist is 100 x (1 - P(incorrect)), so P must mean what it says. Each fold's probabilities were calibrated on the other folds:

| probabilities   |   Brier |    ECE |
|:----------------|--------:|-------:|
| not calibrated  |  0.1344 | 0.0874 |
| isotonic        |  0.1267 | 0.0254 |
| sigmoid         |  0.125  | 0.0158 |

**Chosen: sigmoid** (lowest Brier score).

![calibration](figures/phase4_quality_calibration.png)

## One threshold per exercise

A repetition counts as incorrect when its calibrated P(incorrect) reaches its exercise's threshold. The model's own cut (0.5 before calibration; the class-balanced training already puts it in a good place) is the default. An exercise gets its own threshold (best F1 on a 0.10-0.90 grid) only if, chosen on 4 folds and tried on the 5th, it beats the model's cut on that exercise (higher mean, better in at least 80 % of the folds): thresholds chosen on few people often do not carry over to new ones.

| exercise           |   own threshold (all folds) |   used for the app | F1 at the model's cut   | F1 at its own threshold   | decision                                         |
|:-------------------|----------------------------:|-------------------:|:------------------------|:--------------------------|:-------------------------------------------------|
| squat              |                        0.32 |             0.4417 | 0.773 ± 0.106           | 0.776 ± 0.084             | model's cut: mean 0.776 vs 0.773, wins 3/5 folds |
| sit_to_stand       |                        0.47 |             0.4417 | 0.896 ± 0.069           | 0.875 ± 0.083             | model's cut: mean 0.875 vs 0.896, wins 0/5 folds |
| shoulder_abduction |                        0.34 |             0.4417 | 0.762 ± 0.134           | 0.747 ± 0.142             | model's cut: mean 0.747 vs 0.762, wins 3/5 folds |
| shoulder_flexion   |                        0.5  |             0.4417 | 0.831 ± 0.104           | 0.835 ± 0.103             | model's cut: mean 0.835 vs 0.831, wins 3/5 folds |
| elbow_flexion      |                        0.17 |             0.4417 | 0.536 ± 0.303           | 0.433 ± 0.167             | model's cut: mean 0.433 vs 0.536, wins 1/5 folds |
| knee_extension     |                        0.66 |             0.4417 | 0.915 ± 0.118           | 0.936 ± 0.101             | model's cut: mean 0.936 vs 0.915, wins 2/5 folds |
| other              |                        0.45 |             0.4417 | 0.739 ± 0.056           | 0.733 ± 0.055             | model's cut: mean 0.733 vs 0.739, wins 1/5 folds |

Overall with these thresholds: F1 **0.761 ± 0.037** (cross-fitted).

## Per dataset at the thresholds

| group    |    n | f1            | precision     | recall        | pr_auc        | bal_acc       |
|:---------|-----:|:--------------|:--------------|:--------------|:--------------|:--------------|
| all      | 4499 | 0.761 ± 0.037 | 0.747 ± 0.044 | 0.778 ± 0.061 | 0.821 ± 0.056 | 0.817 ± 0.027 |
| execheck |  597 | 0.865 ± 0.031 | 0.870 ± 0.080 | 0.868 ± 0.064 | 0.948 ± 0.031 | 0.863 ± 0.036 |
| irds     | 1977 | 0.668 ± 0.107 | 0.736 ± 0.097 | 0.637 ± 0.168 | 0.765 ± 0.101 | 0.796 ± 0.074 |
| keraal   |  337 | 0.604 ± 0.265 | 0.576 ± 0.258 | 0.651 ± 0.306 | 0.699 ± 0.211 | 0.454 ± 0.201 |
| uiprmd   | 1588 | 0.779 ± 0.029 | 0.741 ± 0.058 | 0.828 ± 0.055 | 0.853 ± 0.030 | 0.766 ± 0.041 |

## The deep models

| model                  | settings                                                                                                                    | best epoch (median of folds x seeds)   | trials        |
|:-----------------------|:----------------------------------------------------------------------------------------------------------------------------|:---------------------------------------|:--------------|
| A-3a 1D-CNN (TCN)      | {"channels": 128, "kernel": 5, "dropout": 0.1115960183966365, "lr": 0.0003559480082801, "weight_decay": 0.0002243617940206} | -                                      | 15 (3 pruned) |
| A-3b bidirectional GRU | {"hidden": 128, "dropout": 0.1982560505191855, "lr": 0.000968467656354, "weight_decay": 0.0068473131015223}                 | -                                      | 12 (2 pruned) |

The chosen deep model (1D-CNN (TCN), 289,217 parameters) was fitted on all training people with 3 seeds (best epochs [9, 7, 18]) and saved with the calibration map and the thresholds in `models/artifacts/quality_deep/` (not in git). It is **not** part of the chosen model; it is kept for phase 6 (pre-training) and the report.

The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test on the test people (phase 10) gives the honest number.
