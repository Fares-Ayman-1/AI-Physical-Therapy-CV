# Phase 7 (MODEL D, CLINICAL SCORE, AND THE APP'S SCORE FORMULA) report

Made by `python -m models.clinical.score` in 3 minutes.

KIMORE is the only dataset where clinicians scored every set: the total score TS (10-50) = PO (0-15) + CF (7-35). Model D1 predicts TS from the set's reps; D2 checks the app's session-score formula against it. One row per set (never per rep: the score belongs to the set); one camera view per exercise (side for squatting, front for the others). Every number is measured on 5 person-grouped folds of the training people; the 53 test sets are kept for the final test (phase 10).

## Data

| exercise                  |   test |   train |
|:--------------------------|-------:|--------:|
| lifting_of_the_arms       |     13 |      63 |
| lateral_tilt_of_the_trunk |     13 |      60 |
| trunk_rotation            |     14 |      62 |
| squatting                 |     13 |      63 |

The guide's counts (section 3): 248 training and 53 test sets with usable reps — the same. The 76 pelvis-rotation sets (rep cuts uncertain) and 1 lateral-tilt set have no usable reps and are not used. No set has reps of two people (checked).

| group                   |   people |   sets |   mean TS |
|:------------------------|---------:|-------:|----------:|
| back pain (B)           |        6 |     24 |      35.8 |
| healthy expert (E)      |       14 |     55 |      45.1 |
| healthy non-expert (NE) |       22 |     87 |      42.1 |
| Parkinson's (P)         |       13 |     52 |      30.6 |
| stroke (S)              |        8 |     30 |      29.3 |

Set features: for every rep feature its mean, sd, minimum and maximum over the set's reps, plus the number of reps, the mean rep duration, the duration's variation (sd / mean) and the moving joint's range of motion and its consistency (sd / mean). The compact list (53 columns: range, 95th-percentile speed and sd of 12 angle and trunk signals, the spread of their ranges, and the 5 extras) is for the simple models; D-2c uses all 741. The exercise is an input; one shared model for the 4 exercises.

## The ladder (D1)

| step                             | MAE (TS points)   | RMSE           | Spearman      | verdict                                                             |
|:---------------------------------|:------------------|:---------------|:--------------|:--------------------------------------------------------------------|
| D-0a training mean               | 8.461 ± 1.182     | 10.285 ± 1.852 | -             | reference                                                           |
| D-0b mean per exercise           | 8.367 ± 1.036     | 10.149 ± 1.791 | 0.159 ± 0.055 | the number to beat                                                  |
| D-1 ridge                        | 7.548 ± 1.287     | 9.341 ± 1.660  | 0.527 ± 0.060 | kept vs D-0b mean per exercise: mean 7.548 vs 8.367, wins 5/5 folds |
| D-2a LightGBM                    | 6.511 ± 1.192     | 8.126 ± 1.413  | 0.554 ± 0.119 | kept vs D-1 ridge: mean 6.511 vs 7.548, wins 5/5 folds              |
| D-2b LightGBM, PO + CF           | 6.570 ± 1.073     | 8.171 ± 1.330  | 0.558 ± 0.122 | not kept vs D-2a LightGBM: mean 6.570 vs 6.511, wins 2/5 folds      |
| D-2c LightGBM, every set feature | 6.147 ± 0.981     | 7.890 ± 1.348  | 0.598 ± 0.147 | not kept vs D-2a LightGBM: mean 6.147 vs 6.511, wins 3/5 folds      |
| D-3 multiple-instance            | 6.738 ± 1.141     | 8.554 ± 1.661  | 0.561 ± 0.125 | not kept vs D-2a LightGBM: mean 6.738 vs 6.511, wins 1/5 folds      |

**Chosen: D-2a LightGBM.** MAE 6.51 TS points vs 8.37 for the mean per exercise: 22% lower — the guide's aim (at least 20% lower) is met. Spearman rho (mean of the folds) 0.554.

## The chosen model, per exercise and per group

| kind     | group                     |   sets |   MAE |   mean TS |   mean predicted |   Spearman |
|:---------|:--------------------------|-------:|------:|----------:|-----------------:|-----------:|
| exercise | lateral_tilt_of_the_trunk |     60 |  6.35 |      36.3 |             37.1 |      0.675 |
| exercise | lifting_of_the_arms       |     63 |  5.85 |      40.6 |             40.2 |      0.411 |
| exercise | squatting                 |     63 |  7.47 |      36.5 |             36.8 |      0.444 |
| exercise | trunk_rotation            |     62 |  6.33 |      39.4 |             38.2 |      0.461 |
| group    | back pain                 |     24 |  6.11 |      35.8 |             37.2 |      0.529 |
| group    | healthy expert            |     55 |  6.5  |      45.1 |             39.9 |      0.252 |
| group    | healthy non-expert        |     87 |  5.61 |      42.1 |             40.8 |      0.361 |
| group    | Parkinson's               |     52 |  7.87 |      30.6 |             34.2 |      0.654 |
| group    | stroke                    |     30 |  7.04 |      29.3 |             34.3 |      0.184 |

### Inside the groups (Spearman rho, folds pooled)

TS is strongly tied to the person's group. A model that only recognised "this moves like a stroke patient" would order the groups but not the sets inside a group.

| people               |   sets |   all exercises |   lifting_of_the_arms |   lateral_tilt_of_the_trunk |   trunk_rotation |   squatting |
|:---------------------|-------:|----------------:|----------------------:|----------------------------:|-----------------:|------------:|
| all                  |    248 |           0.529 |                 0.411 |                       0.675 |            0.461 |       0.444 |
| healthy (E + NE)     |    142 |           0.283 |                 0.048 |                       0.317 |            0.235 |       0.293 |
| patients (B + P + S) |    106 |           0.561 |                 0.525 |                       0.716 |            0.291 |       0.438 |

Group sanity check (report only, not the goal): the predicted TS separates healthy people from patients with ROC-AUC 0.755.

![predicted vs true](figures/phase7_predicted_vs_true.png)

### The biggest errors

| set               | exercise                  | group              |   reps |   TS |   predicted |   error |   moving range |
|:------------------|:--------------------------|:-------------------|-------:|-----:|------------:|--------:|---------------:|
| kimore/P_ID7_Es1  | lifting_of_the_arms       | Parkinson's        |      5 | 22   |        44.3 |    22.3 |         105.59 |
| kimore/P_ID4_Es2  | lateral_tilt_of_the_trunk | Parkinson's        |      6 | 10   |        32.1 |    22.1 |          14.55 |
| kimore/P_ID11_Es2 | lateral_tilt_of_the_trunk | Parkinson's        |      3 | 12   |        33.6 |    21.6 |          11.38 |
| kimore/P_ID11_Es1 | lifting_of_the_arms       | Parkinson's        |      5 | 14.7 |        34.5 |    19.8 |          61.16 |
| kimore/P_ID4_Es1  | lifting_of_the_arms       | Parkinson's        |      5 | 14   |        33.3 |    19.3 |         117.21 |
| kimore/NE_ID5_Es5 | squatting                 | healthy non-expert |      6 | 21.3 |        40.5 |    19.2 |          87.67 |
| kimore/NE_ID2_Es5 | squatting                 | healthy non-expert |      6 | 19.7 |        38.8 |    19.2 |         111.14 |
| kimore/S_ID10_Es5 | squatting                 | stroke             |      4 | 19.7 |        38.6 |    19   |          68.74 |
| kimore/B_ID1_Es3  | trunk_rotation            | back pain          |      5 | 26   |        44.4 |    18.4 |           0.51 |
| kimore/NE_ID9_Es3 | trunk_rotation            | healthy non-expert |      5 | 50   |        32.3 |   -17.7 |           0.59 |

### What drives the prediction (SHAP, D-2c LightGBM, every set feature fitted on all training sets)

| feature                          |   mean |SHAP| (TS points) |
|:---------------------------------|--------------------------:|
| elbow_left__mean__min            |                     0.69  |
| elbow_right__end__max            |                     0.67  |
| elbow_right__max__std            |                     0.612 |
| trunk_tilt_left__t_max__std      |                     0.591 |
| elbow_right__end__mean           |                     0.44  |
| shoulder_left__t_max__std        |                     0.407 |
| shoulder_left__mean__min         |                     0.395 |
| elbow_left__mean__mean           |                     0.326 |
| n_reps                           |                     0.275 |
| shoulder_width__max_change__mean |                     0.274 |
| elbow_left__start__max           |                     0.257 |
| elbow_left__max__std             |                     0.256 |
| elbow_left__start__mean          |                     0.238 |
| trunk_tilt_mid__t_max__std       |                     0.22  |
| elbow_left__std__min             |                     0.208 |

## Training

| step                             | settings                                                                                                                                                                                                                                      | trials   |
|:---------------------------------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:---------|
| D-1 ridge                        | {"alpha": 62.95513214346259}                                                                                                                                                                                                                  | 20       |
| D-2a LightGBM                    | {"objective": "regression", "num_leaves": 6, "min_child_samples": 11, "learning_rate": 0.013941607782640596, "n_estimators": 900, "colsample_bytree": 0.38355547696733705, "subsample": 0.6900367622519514, "reg_lambda": 2.896351291301411}  | 60       |
| D-2b LightGBM, PO + CF           | {"objective": "regression", "num_leaves": 6, "min_child_samples": 11, "learning_rate": 0.013941607782640596, "n_estimators": 900, "colsample_bytree": 0.38355547696733705, "subsample": 0.6900367622519514, "reg_lambda": 2.896351291301411}  | -        |
| D-2c LightGBM, every set feature | {"objective": "regression", "num_leaves": 10, "min_child_samples": 14, "learning_rate": 0.01162380287691395, "n_estimators": 900, "colsample_bytree": 0.4593606480078152, "subsample": 0.6193069197710884, "reg_lambda": 0.40712498365911065} | 40       |
| D-3 multiple-instance            | {"hidden": 32, "dropout": 0.39571513414818765, "weight_decay": 0.026246398758194366, "rep_drop": 0.27512850210642525, "lr": 0.001}                                                                                                            | 20       |

## D2: the app's session-score formula on KIMORE squatting sets

score = 100 x (0.35 x range-of-motion achievement + 0.35 x share of correct reps + 0.15 x tempo consistency + 0.15 x stability), computed per set as the app does (knee range of motion against the squat's target 100 deg, model A's verdict per rep, rep durations, the trunk-lean rule at 50 deg). 63 training sets of 63 people.

| part | Spearman rho with TS |
|---|---|
| rom_achievement | 0.333 |
| correct_ratio | 0.011 |
| tempo | -0.164 |
| stability | 0.108 |
| app_score | 0.099 |

Weights fitted to TS (non-negative, summing to 1) on 4 folds and judged on the 5th:

|   fold |   sets |   app weights rho |   fitted weights rho |   w_rom_achievement |   w_correct_ratio |   w_tempo |   w_stability |
|-------:|-------:|------------------:|---------------------:|--------------------:|------------------:|----------:|--------------:|
|      0 |     13 |             0.149 |                0.355 |               0.43  |                 0 |     0     |         0.57  |
|      1 |     13 |             0.104 |                0.302 |               0.464 |                 0 |     0.063 |         0.473 |
|      2 |     13 |             0.104 |                0.025 |               0.491 |                 0 |     0     |         0.509 |
|      3 |     12 |             0     |                0.169 |               0.464 |                 0 |     0     |         0.536 |
|      4 |     12 |             0.494 |                0.818 |               0.492 |                 0 |     0     |         0.508 |

Held-out folds pooled: Spearman rho 0.099 with the app's weights, 0.282 with fitted weights. Weights fitted on all 63 training sets: rom_achievement 0.47, correct_ratio 0.00, tempo 0.00, stability 0.53.

Means per group (app score 0-100, TS 10-50, the parts 0-1):

| group              |   app_score |     TS |   rom_achievement |   correct_ratio |   tempo |   stability |   sets |
|:-------------------|------------:|-------:|------------------:|----------------:|--------:|------------:|-------:|
| back pain          |      75.36  | 32.541 |             0.829 |           0.639 |   0.821 |       0.778 |      6 |
| healthy expert     |      87.29  | 42.429 |             0.938 |           0.734 |   0.942 |       0.976 |     14 |
| healthy non-expert |      82.527 | 40.318 |             0.972 |           0.651 |   0.747 |       0.968 |     22 |
| Parkinson's        |      73.995 | 29.606 |             0.72  |           0.579 |   0.901 |       1     |     13 |
| stroke             |      64.726 | 29.424 |             0.606 |           0.45  |   0.851 |       1     |      8 |

Caveats: KIMORE's squat is not the app's mini squat (the app's target angle may not suit it); model A was never checked on KIMORE (it has no rep labels), so the share of correct reps is model A's opinion; about 60 sets is little, and one fold of 12 sets moves rho a lot. **Both weight sets go to the physiotherapist; the app's weights change only with their OK.**

## Not done in this phase

- D-4 (a sequence model on whole set recordings, which could also use the pelvis-rotation sets).
- The final test on the 53 test sets, the MobiPhysio rank check and the model card: phase 10.
- Using D1 in the app needs a new session field and the physiotherapist's OK; KIMORE's exercises are not the app's, so a score for the app's exercises needs more data. A score that partly reflects the diagnosis group must not be shown to patients as "your quality".

Saved: `clinical/model_d.joblib` (D-2a LightGBM, fitted on all 248 training sets) and `final.json`. The settings were tuned on the same 5 folds, so these numbers are slightly optimistic.
