# Phase 6 (MODEL A, SKELETON MODELS AND PRE-TRAINING) report

Made by `python -m models.quality.advanced` in 127 minutes on cuda.

The skeleton models read the 13 joints themselves (x, y, their speeds and a "not seen" mask; the bones are computed inside the network), resampled like the phase 4 models. They train on 3 of the 4 training folds and stop early on the 4th; every number is measured on the 5th, with 3 seeds averaged. Pre-training (step A-4c) hides 15 % of the frames of the training people's unlabelled reps and learns to predict them back; each fold's body was pre-trained WITHOUT that fold's people.

## The ladder

| step                                   | F1            | precision     | recall        | PR-AUC        | balanced accuracy   | Brier         | verdict                                                                                                                                                                                                   |
|:---------------------------------------|:--------------|:--------------|:--------------|:--------------|:--------------------|:--------------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| A-2d phase 2 (LightGBM + per-exercise) | 0.761 ± 0.037 | 0.747 ± 0.044 | 0.778 ± 0.061 | 0.821 ± 0.056 | 0.817 ± 0.027       | 0.134 ± 0.019 | the model to beat (chosen so far)                                                                                                                                                                         |
| A-4a ST-GCN                            | 0.738 ± 0.051 | 0.702 ± 0.030 | 0.782 ± 0.092 | 0.807 ± 0.041 | 0.800 ± 0.041       | 0.137 ± 0.015 | not kept vs A-2d phase 2 (LightGBM + per-exercise): mean 0.738 vs 0.761, wins 2/5 folds, worse on execheck -0.076, uiprmd -0.048; not judged on keraal (both at chance: ROC-AUC 0.46 / 0.50)              |
| A-4b Transformer                       | 0.723 ± 0.019 | 0.640 ± 0.027 | 0.835 ± 0.067 | 0.745 ± 0.050 | 0.789 ± 0.037       | 0.158 ± 0.007 | not kept vs A-2d phase 2 (LightGBM + per-exercise): mean 0.723 vs 0.761, wins 1/5 folds, worse on execheck -0.115, uiprmd -0.038; not judged on keraal (both at chance: ROC-AUC 0.49 / 0.50)              |
| A-4c ST-GCN + pre-training             | 0.668 ± 0.013 | 0.640 ± 0.079 | 0.722 ± 0.114 | 0.688 ± 0.059 | 0.737 ± 0.036       | 0.171 ± 0.030 | not kept vs A-2d phase 2 (LightGBM + per-exercise): mean 0.668 vs 0.761, wins 0/5 folds, worse on execheck -0.193, irds -0.267, uiprmd -0.075; not judged on keraal (both at chance: ROC-AUC 0.40 / 0.50) |
| A-5a ensemble (phase 6: A-2d + A-4a)   | 0.782 ± 0.036 | 0.762 ± 0.040 | 0.805 ± 0.056 | 0.851 ± 0.050 | 0.834 ± 0.029       | 0.115 ± 0.015 | not kept vs A-2d phase 2 (LightGBM + per-exercise): mean 0.782 vs 0.761, wins 3/5 folds; not judged on keraal (both at chance: ROC-AUC 0.49 / 0.50)                                                       |

**Chosen: A-2d phase 2 (LightGBM + per-exercise).** (the earlier choice stays)

## The best model of this phase (A-4a ST-GCN), per group

| group    |    n | f1            | precision     | recall        | pr_auc        | bal_acc       |
|:---------|-----:|:--------------|:--------------|:--------------|:--------------|:--------------|
| all      | 4499 | 0.738 ± 0.051 | 0.702 ± 0.030 | 0.782 ± 0.092 | 0.807 ± 0.041 | 0.800 ± 0.041 |
| execheck |  597 | 0.789 ± 0.110 | 0.755 ± 0.036 | 0.858 ± 0.214 | 0.897 ± 0.093 | 0.785 ± 0.070 |
| irds     | 1977 | 0.662 ± 0.104 | 0.775 ± 0.133 | 0.590 ± 0.130 | 0.707 ± 0.152 | 0.780 ± 0.060 |
| keraal   |  337 | 0.726 ± 0.115 | 0.608 ± 0.155 | 0.938 ± 0.067 | 0.694 ± 0.237 | 0.494 ± 0.019 |
| uiprmd   | 1588 | 0.731 ± 0.072 | 0.684 ± 0.060 | 0.789 ± 0.105 | 0.839 ± 0.049 | 0.714 ± 0.070 |

## Pre-training

Body: ST-GCN with the settings of A-4a. Loss = squared error of the hidden joints' positions (torso lengths squared).

|   without fold |   sequences |   loss first epoch |   loss last epoch |
|---------------:|------------:|-------------------:|------------------:|
|              0 |        9461 |             0.1251 |            0.0047 |
|              1 |        9641 |             0.133  |            0.0043 |
|              2 |        9659 |             0.1247 |            0.0038 |
|              3 |       10413 |             0.1165 |            0.0042 |
|              4 |       10234 |             0.1227 |            0.004  |

## Training

| model                      | settings                                                                                                                     |   best epoch (median of folds x seeds) | trials       |
|:---------------------------|:-----------------------------------------------------------------------------------------------------------------------------|---------------------------------------:|:-------------|
| A-4a ST-GCN                | {"dropout": 0.2506138263770825, "lr": 0.002129428520782759, "weight_decay": 0.0006321291193161587, "width": 32, "kernel": 5} |                                     21 | 4 (0 pruned) |
| A-4b Transformer           | {"dropout": 0.2101015250086212, "lr": 0.0020925553686767305, "weight_decay": 0.0006484905528641925, "layers": 4}             |                                     12 | 4 (0 pruned) |
| A-4c ST-GCN + pre-training | {"dropout": 0.2506138263770825, "lr": 0.002129428520782759, "weight_decay": 0.0006321291193161587, "width": 32, "kernel": 5} |                                      9 | -            |

The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test on the test people (phase 10) gives the honest number.
