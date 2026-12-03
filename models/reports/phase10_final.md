# Phase 10 (FINAL RESULTS) report

Made by `python -m models.final.test`; the test people were predicted once on 2026-11-28 01:30 (in 28 s); this report took 3 minutes.

**The test people were never used for a choice.** Every model below is the one its phase saved (`models/final/load.py`); nothing was trained or changed for this test, and no choice is made from these numbers. Measured: one camera view per sample (the app's view), ExeCheck originals only. Intervals: 95 %, 1000 bootstraps of the test people; a group with one person has none. The 5-fold numbers (training people) are given for comparison.

Test people: UI-PRMD 2, IRDS 5, KERAAL 3 (mainly one person), ExeCheck 1, KIMORE 15; MobiPhysio's 43 people were never trained on (the external test).

## Summary

- **A, rep quality:** F1 of the incorrect class 0.758 [0.637, 0.819] over all test reps (5 folds: 0.767), so the test agrees with the folds. The target of 0.85 per app exercise is met for knee_extension (10 reps, 1 person); not met for the others. Left out of training, a dataset's squats get ROC-AUC 0.44-0.46: the model depends on the dataset. MobiPhysio rank check: rho 0.09.
- **B, exercise recognition:** macro F1 0.938 [0.845, 0.987], accuracy 0.949 [0.884, 0.994] (target 0.9: met on the lab test people; the app's model 0.912 [0.803, 0.970]). On MobiPhysio's phone videos only 65.7% of the abduction reps are recognised (aim 85 %).
- **C1, KERAAL error types (research):** mean macro F1 0.57 against 0.19 for the most common training code, on mainly one person.
- **D, clinical score:** MAE 6.37 [5.17, 7.69] TS points, 22% below the mean per exercise (aim 20 %); Spearman rho 0.650 [0.486, 0.759] (0.6 would be good). Weak on squatting; MobiPhysio rho -0.35. D2: the app's formula orders the test squat sets with rho -0.07, the fitted weights with 0.73.
- **E, movement confidence:** mean ROC-AUC 0.914 (app's model 0.893). False alarms 7.1% of 28 sessions (app 3.6% of 28; aim under 5 %, very few sessions); the alert fires on 44.0% of 25 MobiPhysio abduction sessions, so on phone video it would fire far too often.

No model was changed after these numbers were seen.

## Model A, rep quality (correct / incorrect)

Phase 2's LightGBM with phase 4's calibration and threshold (the model the app runs). Target: F1 of the incorrect class at least 0.85 per app exercise.

| family             |   reps |   incorrect |   people | F1 (incorrect) [95 %]   |   precision |   recall |   PR-AUC |   ROC-AUC |   balanced accuracy |   Brier |
|:-------------------|-------:|------------:|---------:|:------------------------|------------:|---------:|---------:|----------:|--------------------:|--------:|
| squat              |     50 |          25 |        3 | 0.837 [0.000, 1.000]    |       1     |    0.72  |    0.954 |     0.933 |               0.86  |   0.129 |
| sit_to_stand       |     40 |          20 |        2 | 0.816 [0.690, 1.000]    |       0.69  |    1     |    0.956 |     0.94  |               0.775 |   0.12  |
| shoulder_abduction |    133 |          43 |        8 | 0.783 [0.514, 0.951]    |       0.735 |    0.837 |    0.88  |     0.944 |               0.846 |   0.091 |
| shoulder_flexion   |    100 |          43 |        5 | 0.783 [0.000, 0.935]    |       0.735 |    0.837 |    0.73  |     0.859 |               0.805 |   0.149 |
| elbow_flexion      |     80 |          15 |        4 | 0.696 [0.000, 1.000]    |       1     |    0.533 |    0.731 |     0.817 |               0.767 |   0.09  |
| knee_extension     |     10 |           5 |        1 | 1.000 (1 person)        |       1     |    1     |    1     |     1     |               1     |   0.044 |
| other              |    693 |         325 |       11 | 0.741 [0.586, 0.805]    |       0.686 |    0.806 |    0.84  |     0.846 |               0.74  |   0.162 |
| all                |   1106 |         476 |       11 | 0.758 [0.637, 0.819]    |       0.713 |    0.809 |    0.833 |     0.876 |               0.781 |   0.143 |

| dataset   |   reps |   incorrect |   people | F1 (incorrect) [95 %]   |   precision |   recall |   PR-AUC |   ROC-AUC |   balanced accuracy |   Brier |
|:----------|-------:|------------:|---------:|:------------------------|------------:|---------:|---------:|----------:|--------------------:|--------:|
| execheck  |    100 |          50 |        1 | 0.786 (1 person)        |       0.971 |    0.66  |    0.927 |     0.912 |               0.82  |   0.139 |
| irds      |    407 |          87 |        5 | 0.670 [0.165, 0.891]    |       0.58  |    0.793 |    0.664 |     0.895 |               0.818 |   0.11  |
| keraal    |    202 |         142 |        3 | 0.791 [0.333, 0.823]    |       0.701 |    0.908 |    0.83  |     0.633 |               0.496 |   0.214 |
| uiprmd    |    397 |         197 |        2 | 0.770 [0.736, 0.804]    |       0.759 |    0.782 |    0.896 |     0.88  |               0.768 |   0.143 |
| all       |   1106 |         476 |       11 | 0.758 [0.637, 0.819]    |       0.713 |    0.809 |    0.833 |     0.876 |               0.781 |   0.143 |

5-fold numbers of the same model (training people):

| family             |   F1 (5 folds, pooled) |
|:-------------------|-----------------------:|
| squat              |                  0.782 |
| sit_to_stand       |                  0.89  |
| shoulder_abduction |                  0.757 |
| shoulder_flexion   |                  0.855 |
| elbow_flexion      |                  0.592 |
| knee_extension     |                  0.909 |
| all                |                  0.767 |

Target met for: knee_extension. KERAAL's test reps are mainly one person (171 of 202 are keraal_G3_P2); ExeCheck has 1 test person.

**External (MobiPhysio, phone video, no rep labels):** mean quality per set against the physiotherapists' score over 23 abduction sets (204 reps): Spearman rho 0.09 (share of reps called correct: rho 0.00). Model A calls 20% of these reps incorrect.

### Leave one dataset out (training people only)

Model A's settings trained on every dataset but one, measured on the left-out dataset (threshold 0.5, before calibration). If the left-out numbers are much lower than the 5-fold numbers on the same reps, the model learnt the dataset more than the movement.

| exercise           | left-out dataset   |   reps |   incorrect |   F1 left out |   ROC-AUC left out |   F1 5 folds |   ROC-AUC 5 folds | other datasets with this exercise   |
|:-------------------|:-------------------|-------:|------------:|--------------:|-------------------:|-------------:|------------------:|:------------------------------------|
| squat              | execheck           |     60 |          30 |         0.667 |              0.44  |        0.903 |             0.947 | uiprmd                              |
| squat              | uiprmd             |    160 |          80 |         0     |              0.456 |        0.734 |             0.82  | execheck                            |
| shoulder_abduction | execheck           |     60 |          30 |         0.667 |              0.932 |        0.909 |             0.986 | irds, uiprmd                        |
| shoulder_abduction | irds               |    405 |          55 |         0.26  |              0.611 |        0.625 |             0.913 | execheck, uiprmd                    |
| shoulder_abduction | uiprmd             |    160 |          80 |         0.447 |              0.922 |        0.806 |             0.991 | execheck, irds                      |

## Model B, exercise recognition

Target: accuracy and macro F1 at least 0.9 on the test people (look-alike exercises left out, as in training).

| model                            |   reps | macro F1 [95 %]      | accuracy [95 %]      |   balanced accuracy |
|:---------------------------------|-------:|:---------------------|:---------------------|--------------------:|
| B-5a ensemble (chosen, phase 6)  |   1227 | 0.938 [0.845, 0.987] | 0.949 [0.884, 0.994] |               0.934 |
| B-2b LightGBM (the app's model)  |   1227 | 0.912 [0.803, 0.970] | 0.936 [0.861, 0.980] |               0.909 |
| B-4c ST-GCN + pre-training alone |   1227 | 0.905 [0.770, 0.985] | 0.909 [0.797, 0.988] |               0.89  |

5-fold (training people), B-5a: macro F1 0.925, accuracy 0.951.

| class              |   reps |   F1 (chosen) |   F1 (app) |
|:-------------------|-------:|--------------:|-----------:|
| squat              |    119 |         0.967 |      0.951 |
| sit_to_stand       |     40 |         1     |      0.963 |
| shoulder_abduction |    133 |         0.863 |      0.842 |
| shoulder_flexion   |    101 |         0.856 |      0.766 |
| elbow_flexion      |     80 |         0.902 |      0.886 |
| knee_extension     |     10 |         1     |      1     |
| other              |    744 |         0.976 |      0.975 |

| dataset   |   reps |   people |   macro F1 (chosen) |   accuracy (chosen) |   macro F1 (app) |
|:----------|-------:|---------:|--------------------:|--------------------:|-----------------:|
| execheck  |     90 |        1 |               1     |               1     |            0.988 |
| irds      |    372 |        5 |               0.887 |               0.882 |            0.85  |
| keraal    |    204 |        3 |               0.957 |               0.917 |            0.972 |
| kimore    |    204 |       15 |               1     |               1     |            0.985 |
| uiprmd    |    357 |        2 |               0.996 |               0.997 |            0.976 |

Confusion (chosen model; rows = true class):

| true               |   squat |   sit_to_stand |   shoulder_abduction |   shoulder_flexion |   elbow_flexion |   knee_extension |   other |
|:-------------------|--------:|---------------:|---------------------:|-------------------:|----------------:|-----------------:|--------:|
| squat              |     119 |              0 |                    0 |                  0 |               0 |                0 |       0 |
| sit_to_stand       |       0 |             40 |                    0 |                  0 |               0 |                0 |       0 |
| shoulder_abduction |       0 |              0 |                  117 |                  7 |               0 |                0 |       9 |
| shoulder_flexion   |       8 |              0 |                    6 |                 83 |               2 |                0 |       2 |
| elbow_flexion      |       0 |              0 |                    0 |                  3 |              69 |                0 |       8 |
| knee_extension     |       0 |              0 |                    0 |                  0 |               0 |               10 |       0 |
| other              |       0 |              0 |                   15 |                  0 |               2 |                0 |     727 |

**External (MobiPhysio):** abduction reps should be recognised as shoulder abduction (aim at least 85 %), the other exercises as other.

| model   |   abduction reps | recognised as shoulder abduction   |   other exercises' reps | recognised as other   | abduction reps called                                |
|:--------|-----------------:|:-----------------------------------|------------------------:|:----------------------|:-----------------------------------------------------|
| chosen  |              251 | 65.7%                              |                      74 | 74.3%                 | shoulder_abduction 165, other 84, shoulder_flexion 2 |
| app     |              251 | 55.0%                              |                      74 | 77.0%                 | shoulder_abduction 138, other 113                    |

## Model C1, KERAAL error types (research)

Phase 8's logistic regression (one per exercise) on the KERAAL test people's reps with a verified code; the comparison is the most common code of the exercise in the training people. KERAAL's test people are mainly one person.

| exercise       |   reps |   codes |   macro_f1 |   accuracy |   macro F1, most common training code |
|:---------------|-------:|--------:|-----------:|-----------:|--------------------------------------:|
| flank_stretch  |     52 |       3 |      0.565 |      0.596 |                                 0.204 |
| hiding_face    |     46 |       3 |      0.501 |      0.522 |                                 0.195 |
| torso_rotation |     43 |       3 |      0.641 |      0.651 |                                 0.172 |
| mean           |    141 |     nan |      0.569 |      0.59  |                                 0.191 |

| exercise       |   Error1 |   Error2 |   Error3 |
|:---------------|---------:|---------:|---------:|
| flank_stretch  |       15 |       23 |       14 |
| hiding_face    |       19 |       14 |       13 |
| torso_rotation |       14 |       15 |       14 |

| subject           |   reps |
|:------------------|-------:|
| keraal_G3_P2      |    129 |
| keraal_R4_Roscoff |     12 |

Confusion (rows = true code):

| true   |   Error1 |   Error2 |   Error3 |
|:-------|---------:|---------:|---------:|
| Error1 |       25 |        5 |       18 |
| Error2 |        8 |       25 |       19 |
| Error3 |        3 |        5 |       33 |

## Model D, KIMORE clinical score (TS, 10-50)

Phase 7's LightGBM on the set features; D-0b = the training mean of the exercise.

| exercise                  |   sets |   people | MAE [95 %]         |   MAE of D-0b (mean per exercise) | Spearman rho [95 %]   |
|:--------------------------|-------:|---------:|:-------------------|----------------------------------:|:----------------------|
| all                       |     53 |       14 | 6.37 [5.17, 7.69]  |                              8.19 | 0.650 [0.486, 0.759]  |
| lateral_tilt_of_the_trunk |     13 |       13 | 7.15 [4.84, 9.67]  |                             11.42 | 0.790 [0.445, 0.966]  |
| lifting_of_the_arms       |     13 |       13 | 4.56 [2.51, 6.51]  |                              6.07 | 0.501 [-0.086, 0.904] |
| squatting                 |     13 |       13 | 8.81 [6.81, 10.96] |                              8.18 | 0.127 [-0.547, 0.655] |
| trunk_rotation            |     14 |       14 | 5.08 [3.05, 7.07]  |                              7.16 | 0.727 [0.304, 0.932]  |

| group                   |   sets |   people |   MAE |   mean TS |   mean predicted TS |
|:------------------------|-------:|---------:|------:|----------:|--------------------:|
| B (back pain)           |      8 |        2 |  4.35 |      37.9 |                40.1 |
| E (healthy expert)      |      7 |        2 |  5.33 |      42.6 |                41.6 |
| NE (healthy non-expert) |     19 |        5 |  6.18 |      45.8 |                40.7 |
| P (Parkinson's)         |     11 |        3 |  8.53 |      25.4 |                31.5 |
| S (stroke)              |      8 |        2 |  6.81 |      31.9 |                34.8 |

5-fold (training people): MAE 6.50, Spearman rho 0.53. Inside the groups (test sets): healthy rho 0.35, patients rho 0.63; healthy vs patients from the predicted TS: ROC-AUC 0.76.

**External (MobiPhysio):** the model with the "lifting of the arms" exercise on 23 MobiPhysio abduction sets: Spearman rho -0.35 against the physiotherapists' score (mean predicted TS 40.4, mean score 83.0). Another exercise, another scale and phone video: a weak check.

**D2, the app's session-score formula on the 13 test squat sets** (13 people): Spearman rho with TS -0.07 with the app's weights (0.35 / 0.35 / 0.15 / 0.15), 0.73 with the weights fitted on the training sets (rom_achievement 0.47, correct_ratio 0.00, tempo 0.00, stability 0.53).

## Model E, movement confidence

Phase 9's choice E-4b (model A's 1D-CNN space + phase 5's detector) and the app's model (phase 5, E-1b), on the test people's normal reps against their incorrect reps, other exercises and tracking failures (made from the test people's normal reps as in phase 5). ROC-AUC per exercise:

| exercise           |   normal reps |   incorrect (chosen) |   other (chosen) |   failure (chosen) |   mean (chosen) |   incorrect (app) |   other (app) |   failure (app) |   mean (app) |
|:-------------------|--------------:|---------------------:|-----------------:|-------------------:|----------------:|------------------:|--------------:|----------------:|-------------:|
| squat              |            39 |                0.646 |            0.999 |              0.812 |           0.819 |             0.65  |         1     |           0.771 |        0.807 |
| sit_to_stand       |            20 |                0.995 |            1     |              0.917 |           0.971 |             0.985 |         1     |           0.907 |        0.964 |
| shoulder_abduction |            90 |                0.711 |            0.991 |              0.891 |           0.864 |             0.649 |         0.989 |           0.872 |        0.837 |
| shoulder_flexion   |            57 |                0.799 |            0.944 |              0.945 |           0.896 |             0.863 |         0.968 |           0.883 |        0.905 |
| elbow_flexion      |            65 |                0.917 |            0.991 |              0.927 |           0.945 |             0.847 |         0.988 |           0.824 |        0.886 |
| knee_extension     |             5 |                1     |            1     |              0.96  |           0.987 |             1     |         1     |           0.88  |        0.96  |

Mean of the exercises: chosen incorrect 0.845, other 0.987, failure 0.909, mean 0.914; app incorrect 0.832, other 0.991, failure 0.856, mean 0.893.

The alert (at least half of a 10-rep session at confidence 0.2 or less), sessions of one person:

| sessions of                     | chosen E-4b   | app E-1b     | aim          |
|:--------------------------------|:--------------|:-------------|:-------------|
| normal reps (false alarms)      | 7.1% of 28    | 3.6% of 28   | < 5%         |
| incorrect reps                  | 43.8% of 16   | 50.0% of 16  | report       |
| another exercise                | 88.1% of 733  | 86.6% of 733 | >= 90%       |
| tracking failures               | 74.3% of 140  | 62.9% of 140 | >= 90%       |
| MobiPhysio abduction (external) | 44.0% of 25   | 44.0% of 25  | almost never |

KIMORE test squats by group (chosen):

| KIMORE group   |   people |   reps |   median_confidence |   share_at_or_below_0_2 |
|:---------------|---------:|-------:|--------------------:|------------------------:|
| B              |        2 |     10 |               0.527 |                     0   |
| E              |        3 |     14 |               0.505 |                     0   |
| NE             |        4 |     21 |               0.501 |                     0   |
| P              |        3 |     16 |               0.455 |                     0   |
| S              |        2 |      8 |               0.306 |                     0.5 |

## What the test does not cover

- The team's own phone videos (the guide's planned external test for A, B, C2 and E): cancelled on 3 December 2026, so MobiPhysio is the only phone-video check.
- Model C2 (the app's mistake codes) was cancelled with those recordings; model F's networks were not chosen (phase 9), so F has no test here.
- Times per rep in the browser: measured in phase 5 for the exported models only.
