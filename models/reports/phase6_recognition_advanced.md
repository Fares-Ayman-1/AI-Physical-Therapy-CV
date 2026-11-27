# Phase 6 (MODEL B, SKELETON MODELS AND PRE-TRAINING) report

Made by `python -m models.recognition.advanced` in 181 minutes on cuda.

The skeleton models read the 13 joints themselves (x, y, their speeds and a "not seen" mask; the bones are computed inside the network), resampled like the phase 4 models. They train on 3 of the 4 training folds and stop early on the 4th; every number is measured on the 5th, with 3 seeds averaged. Pre-training (step B-4c) hides 15 % of the frames of the training people's unlabelled reps and learns to predict them back; each fold's body was pre-trained WITHOUT that fold's people.

## The ladder

| step                                 | macro F1      | accuracy      | balanced accuracy   | verdict                                                              |
|:-------------------------------------|:--------------|:--------------|:--------------------|:---------------------------------------------------------------------|
| B-2b phase 3 (LightGBM)              | 0.903 ± 0.032 | 0.937 ± 0.016 | 0.905 ± 0.040       | the model to beat (chosen so far)                                    |
| B-4a ST-GCN                          | 0.922 ± 0.042 | 0.944 ± 0.027 | 0.948 ± 0.041       | kept vs B-2b phase 3 (LightGBM): mean 0.922 vs 0.903, wins 4/5 folds |
| B-4b Transformer                     | 0.921 ± 0.030 | 0.946 ± 0.019 | 0.955 ± 0.023       | not kept vs B-4a ST-GCN: mean 0.921 vs 0.922, wins 3/5 folds         |
| B-4c ST-GCN + pre-training           | 0.942 ± 0.028 | 0.945 ± 0.028 | 0.958 ± 0.025       | not kept vs B-4a ST-GCN: mean 0.942 vs 0.922, wins 3/5 folds         |
| B-5a ensemble (phase 6: B-2b + B-4c) | 0.930 ± 0.038 | 0.952 ± 0.025 | 0.938 ± 0.047       | kept vs B-4a ST-GCN: mean 0.930 vs 0.922, wins 4/5 folds             |

**Chosen: B-5a ensemble (phase 6: B-2b + B-4c).**

## The best model of this phase (B-4c ST-GCN + pre-training), per group

| kind               | group              | F1            |
|:-------------------|:-------------------|:--------------|
| class              | squat              | 0.987 ± 0.011 |
| class              | sit_to_stand       | 0.974 ± 0.058 |
| class              | shoulder_abduction | 0.896 ± 0.071 |
| class              | shoulder_flexion   | 0.900 ± 0.060 |
| class              | elbow_flexion      | 0.921 ± 0.074 |
| class              | knee_extension     | 0.950 ± 0.051 |
| class              | other              | 0.965 ± 0.019 |
| dataset (macro F1) | all                | 0.942 ± 0.028 |
| dataset (macro F1) | execheck           | 0.967 ± 0.036 |
| dataset (macro F1) | irds               | 0.920 ± 0.054 |
| dataset (macro F1) | keraal             | 0.944 ± 0.065 |
| dataset (macro F1) | kimore             | 0.984 ± 0.010 |
| dataset (macro F1) | uiprmd             | 0.988 ± 0.017 |

## Pre-training

Body: ST-GCN with the settings of B-4a. Loss = squared error of the hidden joints' positions (torso lengths squared).

|   without fold |   sequences |   loss first epoch |   loss last epoch |
|---------------:|------------:|-------------------:|------------------:|
|              0 |        9461 |             0.1194 |            0.005  |
|              1 |        9641 |             0.1215 |            0.0047 |
|              2 |        9659 |             0.1193 |            0.0044 |
|              3 |       10413 |             0.1087 |            0.0044 |
|              4 |       10234 |             0.1106 |            0.0041 |

## Training

| model                      | settings                                                                                                                        |   best epoch (median of folds x seeds) | trials       |
|:---------------------------|:--------------------------------------------------------------------------------------------------------------------------------|---------------------------------------:|:-------------|
| B-4a ST-GCN                | {"dropout": 0.19799301138121056, "lr": 0.0007747666962830595, "weight_decay": 0.00025851275015813143, "width": 48, "kernel": 9} |                                     37 | 6 (1 pruned) |
| B-4b Transformer           | {"dropout": 0.10773067893109106, "lr": 0.00035594800828016987, "weight_decay": 0.0002243617940206626, "layers": 3}              |                                     27 | 6 (1 pruned) |
| B-4c ST-GCN + pre-training | {"dropout": 0.19799301138121056, "lr": 0.0007747666962830595, "weight_decay": 0.00025851275015813143, "width": 48, "kernel": 9} |                                     36 | -            |

## Calibration of the new choice (cross-fitted)

| probabilities       |   log loss |   ECE (top class) |
|:--------------------|-----------:|------------------:|
| not calibrated      |     0.1708 |            0.0375 |
| temperature scaling |     0.1523 |            0.0103 |

Saved: `recognition_advanced/model_phase6.pt` (244,305 parameters per seed, 3 seeds). Its ONNX export and the app need a follow-up step (the exported models are still the earlier ones).

The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test on the test people (phase 10) gives the honest number.
