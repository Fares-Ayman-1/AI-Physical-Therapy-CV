# Phase 4 (MODEL B, DEEP MODELS, ENSEMBLE, CALIBRATION) report

Made by `python -m models.recognition.deep` in 161 minutes on cuda.

The deep models read a 2-second window (60 frames at 30 fps) of 32 channels: 8 joint angles, 8 trunk and body-line values, the 8 angle speeds and 8 "angle not visible" masks. While training, every epoch takes a new random window of each repetition; to measure, the centred window, as in phase 3. They train on 3 of the 4 training folds and stop early on the 4th; the 3 seeds' probabilities are averaged.

## The ladder

| step                                   | macro F1      | accuracy      | balanced accuracy   | verdict                                                                                                           |
|:---------------------------------------|:--------------|:--------------|:--------------------|:------------------------------------------------------------------------------------------------------------------|
| B-2b phase 3 (LightGBM)                | 0.903 ± 0.032 | 0.937 ± 0.016 | 0.905 ± 0.040       | the model to beat (phase 3)                                                                                       |
| B-3a 1D-CNN (TCN)                      | 0.889 ± 0.046 | 0.932 ± 0.035 | 0.940 ± 0.038       | not kept vs B-2b phase 3 (LightGBM): mean 0.889 vs 0.903, wins 1/5 folds                                          |
| B-3b bidirectional GRU                 | 0.881 ± 0.061 | 0.916 ± 0.049 | 0.924 ± 0.048       | not kept vs B-2b phase 3 (LightGBM): mean 0.881 vs 0.903, wins 1/5 folds, worse on execheck -0.033, keraal -0.030 |
| B-5a ensemble (phase 3 + 1D-CNN (TCN)) | 0.907 ± 0.043 | 0.946 ± 0.020 | 0.919 ± 0.049       | not kept vs B-2b phase 3 (LightGBM): mean 0.907 vs 0.903, wins 3/5 folds                                          |

**Chosen: B-2b phase 3 (LightGBM).**

## Per class (chosen model)

| class              | F1            |
|:-------------------|:--------------|
| squat              | 0.950 ± 0.023 |
| sit_to_stand       | 0.907 ± 0.107 |
| shoulder_abduction | 0.915 ± 0.042 |
| shoulder_flexion   | 0.893 ± 0.047 |
| elbow_flexion      | 0.915 ± 0.037 |
| knee_extension     | 0.776 ± 0.120 |
| other              | 0.961 ± 0.011 |

## Per dataset (chosen model)

| group    |    n | macro_f1      | accuracy      |
|:---------|-----:|:--------------|:--------------|
| all      | 4999 | 0.903 ± 0.032 | 0.937 ± 0.016 |
| execheck |  537 | 0.915 ± 0.023 | 0.920 ± 0.024 |
| irds     | 1770 | 0.912 ± 0.033 | 0.906 ± 0.032 |
| keraal   |  408 | 0.989 ± 0.013 | 0.978 ± 0.025 |
| kimore   |  856 | 0.970 ± 0.010 | 0.969 ± 0.009 |
| uiprmd   | 1428 | 0.948 ± 0.038 | 0.961 ± 0.030 |

## Calibration

The app takes a vote over the last 3 seconds, so the probabilities should mean what they say. Each fold's temperature was fitted on the other folds:

| probabilities       |   log loss |   ECE (top class) |
|:--------------------|-----------:|------------------:|
| not calibrated      |     0.2192 |            0.0261 |
| temperature scaling |     0.1973 |            0.0077 |

Temperature for the app (all folds): **1.456** (above 1 = the model was too sure).

## The deep models

| model                  | settings                                                                                                          |   best epoch (median) | trials        |
|:-----------------------|:------------------------------------------------------------------------------------------------------------------|----------------------:|:--------------|
| B-3a 1D-CNN (TCN)      | {"dropout": 0.2, "lr": 0.001, "weight_decay": 0.001, "channels": 64, "kernel": 5}                                 |                    18 | 12 (1 pruned) |
| B-3b bidirectional GRU | {"dropout": 0.2551239900139518, "lr": 0.0006969222454181018, "weight_decay": 0.0024913754229776547, "hidden": 64} |                    17 | 10 (0 pruned) |

The best deep model (1D-CNN (TCN), 83,271 parameters) was fitted on all training people with 3 seeds (best epochs [66, 19, 25]) and saved in `models/artifacts/recognition_deep/` (not in git). It is not part of the chosen model.

The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test and the MobiPhysio phone videos (phase 10) give the honest numbers.
