# Phase 2 (MODEL A, CLASSIC LADDER) report

Made by `python -m models.quality.classic` in 6 minutes.

Model A looks at one finished repetition and gives the probability that it is **incorrect**. All numbers are means ± standard deviations over the 5 person-grouped folds (people never seen in training), one row per repetition (the app's camera view). The test people are not used yet.

## The ladder

| step                       | F1            | precision     | recall        | PR-AUC        | balanced accuracy   | verdict                                                                                                                          |
|:---------------------------|:--------------|:--------------|:--------------|:--------------|:--------------------|:---------------------------------------------------------------------------------------------------------------------------------|
| A-0b always incorrect      | 0.524 ± 0.059 | 0.357 ± 0.055 | 1.000 ± 0.000 | 0.357 ± 0.055 | 0.500 ± 0.000       | floor (phase 1)                                                                                                                  |
| A-1 logistic regression    | 0.654 ± 0.026 | 0.645 ± 0.035 | 0.670 ± 0.068 | 0.684 ± 0.020 | 0.731 ± 0.039       | kept vs A-0b always incorrect: mean 0.654 vs 0.524, wins 5/5 folds; not judged on keraal (both at chance: ROC-AUC 0.44 / 0.50)   |
| A-2a random forest         | 0.713 ± 0.031 | 0.727 ± 0.039 | 0.703 ± 0.058 | 0.776 ± 0.022 | 0.777 ± 0.028       | kept vs A-1 logistic regression: mean 0.713 vs 0.654, wins 5/5 folds; not judged on keraal (both at chance: ROC-AUC 0.45 / 0.44) |
| A-2b LightGBM              | 0.744 ± 0.046 | 0.745 ± 0.047 | 0.747 ± 0.069 | 0.805 ± 0.057 | 0.804 ± 0.033       | kept vs A-2a random forest: mean 0.744 vs 0.713, wins 4/5 folds; not judged on keraal (both at chance: ROC-AUC 0.50 / 0.45)      |
| A-2c XGBoost               | 0.738 ± 0.037 | 0.736 ± 0.055 | 0.743 ± 0.049 | 0.802 ± 0.043 | 0.798 ± 0.026       | not kept vs A-2b LightGBM: mean 0.738 vs 0.744, wins 2/5 folds; not judged on keraal (both at chance: ROC-AUC 0.49 / 0.50)       |
| A-2e without body shape    | 0.732 ± 0.048 | 0.731 ± 0.046 | 0.736 ± 0.069 | 0.798 ± 0.057 | 0.794 ± 0.035       | not kept (F1 change -0.012)                                                                                                      |
| A-2d shared + per-exercise | 0.761 ± 0.037 | 0.747 ± 0.044 | 0.778 ± 0.061 | 0.821 ± 0.056 | 0.817 ± 0.027       | **chosen**: the shared model + the exercises' own models that won                                                                |

**Best shared model: A-2b LightGBM.** A step is kept only if its mean F1 is higher, it wins in at least 4 of 5 folds and it is not more than 0.03 worse on any dataset. Two exceptions to the per-dataset part:

- against the floor: two thirds of KERAAL's repetitions are incorrect, so answering *incorrect* every time scores a high F1 there without learning anything;
- a dataset on which both models are at chance (pooled ROC-AUC below 0.55) is not judged: neither model learned anything there to lose, and its differences are noise. This was agreed on 12 Nov 2026 after KERAAL (two or three people per fold) vetoed LightGBM, which was better on every other dataset; the strict rule had kept the random forest (F1 0.713).

**KERAAL is the weak spot:** see its balanced accuracy below. Its three exercises are not in the app, its camera position is not documented, and its folds hold very few people (one person holds most of fold 1).

The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test on the test people (phase 10) gives the honest number.

## Per dataset (chosen model)

| group    |    n | f1            | precision     | recall        | pr_auc        | bal_acc       |
|:---------|-----:|:--------------|:--------------|:--------------|:--------------|:--------------|
| all      | 4499 | 0.761 ± 0.037 | 0.747 ± 0.044 | 0.778 ± 0.061 | 0.821 ± 0.056 | 0.817 ± 0.027 |
| execheck |  597 | 0.865 ± 0.031 | 0.870 ± 0.080 | 0.868 ± 0.064 | 0.948 ± 0.031 | 0.863 ± 0.036 |
| irds     | 1977 | 0.668 ± 0.107 | 0.736 ± 0.097 | 0.637 ± 0.168 | 0.765 ± 0.101 | 0.796 ± 0.074 |
| keraal   |  337 | 0.604 ± 0.265 | 0.576 ± 0.258 | 0.651 ± 0.306 | 0.699 ± 0.211 | 0.454 ± 0.201 |
| uiprmd   | 1588 | 0.779 ± 0.029 | 0.741 ± 0.058 | 0.828 ± 0.055 | 0.853 ± 0.030 | 0.766 ± 0.041 |

## Per app exercise (chosen model)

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

## Against the app's rules

The app judges a repetition with hand-written checks (`backend/app/seed/library.py`). Here they are applied to the same repetitions: a repetition is incorrect for the rules when any check fires.

| exercise           |   reps | app rules F1   | A-2b LightGBM F1   | chosen (shared + per-exercise) F1   | app rules bal. acc.   | chosen bal. acc.   |
|:-------------------|-------:|:---------------|:-------------------|:------------------------------------|:----------------------|:-------------------|
| knee_extension     |     60 | 0.000 ± 0.000  | 0.915 ± 0.118      | 0.915 ± 0.118                       | 0.500 ± 0.000         | 0.890 ± 0.167      |
| squat              |    220 | 0.336 ± 0.157  | 0.773 ± 0.106      | 0.773 ± 0.106                       | 0.546 ± 0.025         | 0.766 ± 0.144      |
| sit_to_stand       |    160 | 0.000 ± 0.000  | 0.896 ± 0.069      | 0.896 ± 0.069                       | 0.495 ± 0.011         | 0.900 ± 0.064      |
| shoulder_abduction |    625 | 0.652 ± 0.111  | 0.762 ± 0.134      | 0.762 ± 0.134                       | 0.755 ± 0.067         | 0.824 ± 0.087      |
| elbow_flexion      |    428 | 0.381 ± 0.254  | 0.536 ± 0.303      | 0.536 ± 0.303                       | 0.739 ± 0.137         | 0.765 ± 0.184      |

How often each rule fires:

| exercise           | check             | fires on correct reps   | fires on incorrect reps   |
|:-------------------|:------------------|:------------------------|:--------------------------|
| knee_extension     | rom               | 0%                      | 0%                        |
| knee_extension     | too_fast          | 0%                      | 0%                        |
| squat              | rom               | 0%                      | 8%                        |
| squat              | trunk_tilt        | 15%                     | 19%                       |
| squat              | too_fast          | 0%                      | 0%                        |
| sit_to_stand       | too_fast          | 1%                      | 0%                        |
| shoulder_abduction | rom               | 6%                      | 56%                       |
| shoulder_abduction | trunk_tilt_change | 1%                      | 9%                        |
| shoulder_abduction | too_fast          | 3%                      | 4%                        |
| elbow_flexion      | rom               | 1%                      | 58%                       |
| elbow_flexion      | upper_arm_drift   | 13%                     | 47%                       |
| elbow_flexion      | trunk_tilt_change | 1%                      | 3%                        |
| elbow_flexion      | too_fast          | 13%                     | 7%                        |

- The shoulder-shrug check cannot be computed (the data has no ear point).
- Approximations: the rep duration is the cut repetition's length, and the rules' starting values are the first frame of the cut repetition (the app uses its rep counter's thresholds).
- `knee_extension` is ExeCheck's standing leg extension, a stand-in: the knee is straight in correct and incorrect repetitions alike, so the app's range rule never fires. `sit_to_stand` has no target angle in the library, so only the speed rule exists.

## One shared model or one model per exercise

| exercise           | shared model   | own model     | kept         | why                                 |
|:-------------------|:---------------|:--------------|:-------------|:------------------------------------|
| squat              | 0.773 ± 0.106  | 0.755 ± 0.156 | shared model | mean 0.755 vs 0.773, wins 2/5 folds |
| shoulder_abduction | 0.762 ± 0.134  | 0.795 ± 0.155 | shared model | mean 0.795 vs 0.762, wins 3/5 folds |
| shoulder_flexion   | 0.685 ± 0.140  | 0.831 ± 0.104 | own model    | mean 0.831 vs 0.685, wins 5/5 folds |
| elbow_flexion      | 0.536 ± 0.303  | 0.590 ± 0.334 | shared model | mean 0.590 vs 0.536, wins 2/5 folds |

An exercise gets its own model only if that model beats the shared model on that exercise (higher mean, better in at least 4 of 5 folds).

## Body-shape features

Without `shoulder_width__*` and `hip_width__*` the F1 changes by -0.012. Kept with them: the drop is 0.01 or more.

In the SHAP ranking below, 1 of the top 20 inputs are body-shape features.

## What the model looks at (SHAP, chosen shared model)

![SHAP](figures/phase2_shap.png)

| feature                    |   mean abs SHAP | share of total   |
|:---------------------------|----------------:|:-----------------|
| shoulder_right__mean       |        0.369409 | 2.6%             |
| shoulder_right__max_change |        0.263491 | 1.8%             |
| shoulder_left__mean        |        0.260663 | 1.8%             |
| n_frames                   |        0.25099  | 1.7%             |
| family_elbow_flexion       |        0.243136 | 1.7%             |
| shoulder_right__range      |        0.23501  | 1.6%             |
| trunk_lean__range          |        0.215503 | 1.5%             |
| trunk_lean__std            |        0.214189 | 1.5%             |
| trunk_lean__max_change     |        0.213903 | 1.5%             |
| shoulder_right__std        |        0.21253  | 1.5%             |
| family_shoulder_abduction  |        0.211182 | 1.5%             |
| elbow_right__mean          |        0.209166 | 1.4%             |
| shoulder_left__max_change  |        0.203182 | 1.4%             |
| hip_width__max             |        0.202128 | 1.4%             |
| family_other               |        0.191088 | 1.3%             |
| knee_left__speed_p95       |        0.176562 | 1.2%             |
| elbow_left__std            |        0.174005 | 1.2%             |
| elbow_left__mean           |        0.172992 | 1.2%             |
| trunk_tilt_right__max      |        0.172854 | 1.2%             |
| shoulder_left__range       |        0.172805 | 1.2%             |

## Errors

### By camera view

| camera   |    n |    F1 |   PR-AUC |   balanced accuracy |
|:---------|-----:|------:|---------:|--------------------:|
| front    | 2881 | 0.776 |    0.842 |               0.824 |
| side     | 1281 | 0.803 |    0.876 |               0.863 |
| unknown  |  337 | 0.67  |    0.639 |               0.507 |

### Confusion per dataset (threshold 0.5)

| dataset   |   correct -> correct |   correct -> incorrect |   incorrect -> correct |   incorrect -> incorrect |
|:----------|---------------------:|-----------------------:|-----------------------:|-------------------------:|
| execheck  |                  253 |                     44 |                     37 |                      263 |
| irds      |                 1566 |                     78 |                    112 |                      221 |
| keraal    |                   39 |                     76 |                     72 |                      150 |
| uiprmd    |                  585 |                    215 |                    142 |                      646 |

### The most confident wrong answers

| sample                     | dataset   | exercise                    | label     |   P(incorrect) | rep flags   | cut     |
|:---------------------------|:----------|:----------------------------|:----------|---------------:|:------------|:--------|
| G1A-CTK-R5-Roscoff-045#r01 | keraal    | hiding_face                 | correct   |          1     |             | not_cut |
| G1A-CTK-R5-Roscoff-063#r01 | keraal    | hiding_face                 | correct   |          1     |             | not_cut |
| G1A-CTK-R5-Roscoff-097#r01 | keraal    | hiding_face                 | correct   |          1     |             | not_cut |
| m08_s05_e08#r01            | uiprmd    | standing_shoulder_extension | correct   |          1     |             | not_cut |
| m08_s05_e01#r01            | uiprmd    | standing_shoulder_extension | correct   |          1     |             | not_cut |
| G1A-CTK-R5-Roscoff-050#r01 | keraal    | hiding_face                 | correct   |          0.999 |             | not_cut |
| m08_s05_e03#r01            | uiprmd    | standing_shoulder_extension | correct   |          0.999 |             | not_cut |
| m08_s05_e04#r01            | uiprmd    | standing_shoulder_extension | correct   |          0.999 |             | not_cut |
| G1A-CTK-R5-Roscoff-085#r01 | keraal    | hiding_face                 | correct   |          0.999 |             | not_cut |
| G1A-CTK-R5-Roscoff-049#r01 | keraal    | hiding_face                 | correct   |          0.999 |             | not_cut |
| m08_s05_e05#r01            | uiprmd    | standing_shoulder_extension | correct   |          0.999 |             | not_cut |
| m03_s01_e01#r01            | uiprmd    | inline_lunge                | correct   |          0.999 |             | not_cut |
| m04_s08_e06_inc#r01        | uiprmd    | side_lunge                  | incorrect |          0.001 |             | not_cut |
| m08_s05_e09#r01            | uiprmd    | standing_shoulder_extension | correct   |          0.999 |             | not_cut |
| m08_s05_e07#r01            | uiprmd    | standing_shoulder_extension | correct   |          0.999 |             | not_cut |

## Settings

| step                    | settings                                                                                                                                                                                                                      |
|:------------------------|:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| A-1 logistic regression | {"C": 0.565637410268147}                                                                                                                                                                                                      |
| A-2a random forest      | {"max_depth": null, "min_samples_leaf": 13, "max_features": "0.1"}                                                                                                                                                            |
| A-2b LightGBM           | {"num_leaves": 35, "learning_rate": 0.0457641762599516, "n_estimators": 1000, "min_child_samples": 37, "colsample_bytree": 0.5620795200262347, "subsample": 0.8548260196999112, "reg_lambda": 2.3299294459601074}             |
| A-2c XGBoost            | {"max_depth": 6, "learning_rate": 0.0355228355282132, "n_estimators": 1300, "subsample": 0.7623807307428213, "colsample_bytree": 0.9357552334128876, "min_child_weight": 2.3297555648319728, "reg_lambda": 2.263928461642195} |

Saved in `models/artifacts/quality_classic/` (not in git): the tuning trials, `params.json`, and the chosen models fitted on all training people (`model_a_classic.joblib`). Out-of-fold predictions of every step are in `models/artifacts/oof/` for the ensemble and calibration of phase 4.
