# Phase 8 (MODEL C1, KERAAL ERROR TYPES) report

Made by `python -m models.mistakes.keraal` in 2.3 minutes.

Model C says *what* is wrong with a rep. No public dataset labels the app's mistake codes, so C1 is a research experiment on KERAAL's own error codes (Error1-3 of three exercises that are not app exercises). It tells us how far mistake types can be learnt from summary features and frame features with this little data; **it is not a model for the app** (C2, on the team's own recordings, is). Models trained on KERAAL inherit its non-commercial licence (CC BY-NC-SA).

## Data

| exercise       | split   |   Error1 |   Error2 |   Error3 |
|:---------------|:--------|---------:|---------:|---------:|
| flank_stretch  | test    |       15 |       23 |       14 |
| flank_stretch  | train   |       19 |       38 |       22 |
| hiding_face    | test    |       19 |       14 |       13 |
| hiding_face    | train   |       28 |       20 |       23 |
| torso_rotation | test    |       14 |       15 |       14 |
| torso_rotation | train   |       18 |       21 |       17 |

The guide's counts (train / test per exercise): the same. Reps on which the two annotators disagree on the error are left out (17).

### Who has the error reps (training people)

| subject           | group   |   error reps |
|:------------------|:--------|-------------:|
| keraal_G3_P1      | 3       |          125 |
| keraal_G3_P3      | 3       |           33 |
| keraal_R1_Brest   | 1A      |           20 |
| keraal_R5_Roscoff | 1A      |           10 |
| keraal_R2_Brest   | 1A      |            7 |
| keraal_R3_Brest   | 1A      |            6 |
| keraal_S3_Roscoff | 2A      |            3 |
| keraal_S6_Roscoff | 2A      |            2 |

Only **8 of the 13 training people** have labelled error reps, and one person (G3_P1) has 125 of the 206. Leave-one-person-out therefore has 8 folds; when G3_P1 is left out, the models learn from the other 81 reps only.

### Which codes each group has (training people)

| exercise       | group   |   Error1 |   Error2 |   Error3 |
|:---------------|:--------|---------:|---------:|---------:|
| flank_stretch  | 1A/2A   |        0 |       23 |        0 |
| flank_stretch  | 3       |       19 |       15 |       22 |
| hiding_face    | 1A/2A   |       11 |        0 |        5 |
| hiding_face    | 3       |       17 |       20 |       18 |
| torso_rotation | 1A/2A   |        3 |        6 |        0 |
| torso_rotation | 3       |       15 |       15 |       17 |

**This is the main limit of C1.** The codes are decoded only for groups 1A/2A (torso rotation and flank stretch), but there almost every error rep of an exercise has the same code (flank stretch: all Error2; torso rotation: mostly Error2). So the decoded reps cannot test whether a model tells the codes apart; they only test whether it gives the one common code. The three-way task lives in group 3, whose codes are not documented (same names, maybe other meanings). Hiding face is never decoded. Groups 2A and 3 may contain the same people under other ids (the dataset cannot tell).

## The ladder (leave-one-person-out, pooled)

Inputs: 184 summary features + the number of frames and the duration (the allow-list); the CNN reads the 32 frame channels. Every code weighs the same in training. Chance macro F1 is about 0.33.

| step                     |   macro F1 (mean of 3) |   ELK |   CTK |   RTK | groups                                                        | verdict                                                                                                                              |
|:-------------------------|-----------------------:|------:|------:|------:|:--------------------------------------------------------------|:-------------------------------------------------------------------------------------------------------------------------------------|
| C1-0 most common code    |                  0.195 | 0.217 | 0.187 | 0.182 | group 3 macro F1 0.154; groups 1A/2A accuracy 0.729 (48 reps) | the number to beat                                                                                                                   |
| C1-1 logistic regression |                  0.441 | 0.397 | 0.32  | 0.606 | group 3 macro F1 0.298; groups 1A/2A accuracy 0.833 (48 reps) | kept vs C1-0 most common code: macro F1 0.441 vs 0.195, higher on 3/3 exercises, at least as good in 99% of person bootstraps        |
| C1-2 LightGBM            |                  0.436 | 0.416 | 0.512 | 0.38  | group 3 macro F1 0.343; groups 1A/2A accuracy 0.833 (48 reps) | not kept vs C1-1 logistic regression: macro F1 0.436 vs 0.441, higher on 2/3 exercises, at least as good in 72% of person bootstraps |
| C1-3 1D-CNN              |                  0.446 | 0.381 | 0.673 | 0.282 | group 3 macro F1 0.445; groups 1A/2A accuracy 0.562 (48 reps) | not kept vs C1-1 logistic regression: macro F1 0.446 vs 0.441, higher on 1/3 exercises, at least as good in 60% of person bootstraps |

Ladder rule (lopo.beats): higher mean macro F1 over the 3 exercises, higher on at least 2 of 3 exercises, and at least as good in 80 % of person bootstraps.

**Best: C1-1 logistic regression.**

### Per exercise and group

| part                          |   reps |   codes |   macro_f1 |   accuracy |
|:------------------------------|-------:|--------:|-----------:|-----------:|
| flank_stretch / group 3       |     56 |       3 |      0.157 |      0.304 |
| flank_stretch / groups 1A/2A  |     23 |       1 |      1     |      1     |
| hiding_face / group 3         |     55 |       3 |      0.196 |      0.327 |
| hiding_face / groups 1A/2A    |     16 |       2 |      0.407 |      0.688 |
| torso_rotation / group 3      |     47 |       3 |      0.541 |      0.617 |
| torso_rotation / groups 1A/2A |      9 |       2 |      0.667 |      0.667 |

Macro F1 is over the codes that occur in that part; in groups 1A/2A that is often one code, so read the accuracy there.

### Group 3 only (all 3 codes in every exercise)

| step                     |   group 3 macro F1 (mean of 3) |   ELK |   CTK |   RTK |   reps |
|:-------------------------|-------------------------------:|------:|------:|------:|-------:|
| C1-0 most common code    |                          0.154 | 0.141 | 0.16  | 0.161 |    158 |
| C1-1 logistic regression |                          0.298 | 0.157 | 0.196 | 0.541 |    158 |
| C1-2 LightGBM            |                          0.343 | 0.252 | 0.431 | 0.346 |    158 |
| C1-3 1D-CNN              |                          0.445 | 0.373 | 0.71  | 0.252 |    158 |

On the real three-way task the ranking is different: **C1-3 1D-CNN** is best on group 3 (0.445; chance about 0.33), while C1-1 logistic regression has 0.298. The pooled score adds groups 1A/2A, where a model wins by giving the group's one common code.

### Is it the mistake or the group? (share of each predicted code, C1-1 logistic regression)

| exercise       | group   |   Error1 |   Error2 |   Error3 |   reps |
|:---------------|:--------|---------:|---------:|---------:|-------:|
| flank_stretch  | 1A/2A   |     0    |     1    |     0    |     23 |
| flank_stretch  | 3       |     0.95 |     0.05 |     0    |     56 |
| hiding_face    | 1A/2A   |     1    |     0    |     0    |     16 |
| hiding_face    | 3       |     0.07 |     0    |     0.93 |     55 |
| torso_rotation | 1A/2A   |     0.67 |     0.33 |     0    |      9 |
| torso_rotation | 3       |     0.68 |     0.04 |     0.28 |     47 |

In flank stretch every 1A/2A error rep is Error2 and the patients move differently from the group 3 volunteers, so "looks like a patient" is enough to predict Error2 there. If the share of Error2 is high for 1A/2A and low for group 3 Error2 reps, the model has partly learnt the group (a shortcut), not the mistake.

### Per left-out person

| subject           | group   |   reps |   accuracy |
|:------------------|:--------|-------:|-----------:|
| keraal_G3_P1      | 3       |    125 |      0.4   |
| keraal_G3_P3      | 3       |     33 |      0.424 |
| keraal_R1_Brest   | 1A      |     20 |      0.85  |
| keraal_R5_Roscoff | 1A      |     10 |      1     |
| keraal_R2_Brest   | 1A      |      7 |      0.286 |
| keraal_R3_Brest   | 1A      |      6 |      1     |
| keraal_S3_Roscoff | 2A      |      3 |      1     |
| keraal_S6_Roscoff | 2A      |      2 |      1     |

### Confusion per exercise

**flank_stretch**

| true   |   Error1 |   Error2 |
|:-------|---------:|---------:|
| Error1 |       17 |        2 |
| Error2 |       15 |       23 |
| Error3 |       21 |        1 |

**hiding_face**

| true   |   Error1 |   Error3 |
|:-------|---------:|---------:|
| Error1 |       12 |       16 |
| Error2 |        2 |       18 |
| Error3 |        6 |       17 |

**torso_rotation**

| true   |   Error1 |   Error2 |   Error3 |
|:-------|---------:|---------:|---------:|
| Error1 |       18 |        0 |        0 |
| Error2 |       17 |        4 |        0 |
| Error3 |        3 |        1 |       13 |

### What LightGBM looks at (SHAP, C1-2's settings, fitted per exercise on all 206 training reps)

| exercise       | code   | top features                                                                                                 | of the top 5 fit the decoded meaning   |
|:---------------|:-------|:-------------------------------------------------------------------------------------------------------------|:---------------------------------------|
| flank_stretch  | Error1 | knee_right__end, hip_left__mean, hip_right__std, elbow_left__end, shoulder_left__range                       | 2 / 5                                  |
| flank_stretch  | Error2 | trunk_tilt_left__mean, trunk_tilt_mid__mean, trunk_lean__range, trunk_lean__min, trunk_lean__std             | 5 / 5                                  |
| flank_stretch  | Error3 | shoulder_left__end, hip_line_tilt__end, elbow_left__mean, elbow_left__end, hip_width__mean                   | 2 / 5                                  |
| hiding_face    | Error1 | shoulder_right__std, shoulder_right__end, elbow_right__end, hip_left__max, shoulder_left__end                | not decoded                            |
| hiding_face    | Error2 | elbow_left__range, elbow_left__max_change, elbow_left__speed_p95, shoulder_width__end, shoulder_right__std   | not decoded                            |
| hiding_face    | Error3 | elbow_left__mean, shoulder_right__std, elbow_left__max_change, shoulder_left__min, trunk_tilt_mid__mean      | not decoded                            |
| torso_rotation | Error1 | shoulder_left__mean, shoulder_right__mean, shoulder_right__max, knee_left__min, shoulder_left__max           | 4 / 5                                  |
| torso_rotation | Error2 | trunk_tilt_mid__range, hip_right__speed_p95, shoulder_left__mean, trunk_tilt_mid__max, hip_left__speed_p95   | 0 / 5                                  |
| torso_rotation | Error3 | trunk_tilt_mid__speed_p95, trunk_lean__std, trunk_lean__speed_p95, trunk_tilt_mid__std, trunk_tilt_mid__mean | 5 / 5                                  |

The decoded meanings would need: torso rotation Error1 arm height (shoulder angles), Error2 trunk turn (seen from the camera as the shoulder width or shoulder-line tilt), Error3 sideways lean (trunk lean / tilt, hips); flank stretch Error1 the other arm (shoulder / elbow), Error2 no lean, Error3 too much lean (trunk lean / tilt, hips). The fitted models learn mostly from group 3, where the codes are not documented, so a match or mismatch here does not prove what the codes mean.

## Four classes: can one model do A and C together on KERAAL?

Correct reps (verified) added: 115 training reps of 13 people; leave-one-person-out over those people. Chance 4-class macro F1 is about 0.25.

| model                                   |   4-class macro F1 | settings                                                                                                                                             |
|:----------------------------------------|-------------------:|:-----------------------------------------------------------------------------------------------------------------------------------------------------|
| C1-4a four classes, logistic regression |              0.347 | {"C": 1.0}                                                                                                                                           |
| C1-4b four classes, LightGBM            |              0.287 | {"num_leaves": 7, "min_child_samples": 10, "n_estimators": 100, "learning_rate": 0.05, "colsample_bytree": 0.5, "subsample": 0.8, "reg_lambda": 1.0} |

| exercise       |   4 classes: macro F1 |   4 classes: the codes of incorrect reps |   C1-1 logistic regression: the same reps |   4 classes: ROC-AUC incorrect vs correct |   model A (A-2d, 5 folds): ROC-AUC |
|:---------------|----------------------:|-----------------------------------------:|------------------------------------------:|------------------------------------------:|-----------------------------------:|
| flank_stretch  |                 0.279 |                                    0.361 |                                     0.397 |                                     0.621 |                              0.307 |
| hiding_face    |                 0.343 |                                    0.421 |                                     0.32  |                                     0.508 |                              0.609 |
| torso_rotation |                 0.418 |                                    0.822 |                                     0.606 |                                     0.664 |                              0.496 |

The codes of incorrect reps from the 4-class model (argmax over Error1-3) against the chosen 3-class step on the same reps show whether adding the correct reps helps or hurts the codes. Model A's ROC-AUC comes from its own 5 folds (other people per fold), so it is context, not a head-to-head comparison.

## Training

Logistic regression: C from 0.003 to 1.0 (6 values); LightGBM: 12 settings (leaves 7 / 15, 5 / 10 / 20 reps per leaf, 100 / 300 trees, learning rate 0.05, half the features per tree). The best setting of each grid is chosen on the same leave-one-person-out it is measured on: those numbers are slightly optimistic. 1D-CNN: the phase 4 TCN with 32 channels ({"channels": 32, "kernel": 5, "dropout": 0.3, "lr": 0.001, "weight_decay": 0.01}), 3 seeds averaged, early stopping on 20 % of the training reps; best epochs 9-109 (median 59).

## What this means

- Mistake types can be learnt a little from KERAAL: C1-1 logistic regression reaches macro F1 0.44 against 0.20 for the most common code, but on group 3 alone the best step reaches only 0.45 (chance about 0.33). The steps are within noise of each other (the person bootstraps), with 8 people of whom one has 60 % of the reps.
- Where the codes are decoded (1A/2A), each exercise has almost one code, so C1 cannot show that a model recognises a decoded mistake; where all codes occur (group 3), their meaning is not documented.
- One model for correct + the 3 codes does not replace model A here: correct vs incorrect ROC-AUC 0.51-0.66 per exercise.
- So C1 is a research result: it shows the method (leave-one-person-out, per-group reading, the shortcut check) that C2 will use on the team's own recordings, where every rep has a known code and every person makes every mistake.

## Not done in this phase

- The test people (99 error reps of 2 people, mostly G3_P2): once, in the final test (phase 10).
- C2 (the app's mistake codes) needs the team's own recordings; nothing of C1 goes into the app.

Saved: `mistakes/final.json` (C1-1 logistic regression), `mistakes/model_c1.joblib` (fitted per exercise on all training reps), the grids' scores and the out-of-fold predictions.
