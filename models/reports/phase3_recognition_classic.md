# Phase 3 (MODEL B, CLASSIC LADDER) report

Made by `python -m models.recognition.classic` in 18 minutes.

Model B looks at the last **2 seconds** of movement (a 60-frame window) and says which exercise it is: one of the 6 app exercises or `other`. The app uses it for the warning "this does not look like the planned exercise". Numbers are means ± standard deviations over the 5 person-grouped folds, one centred window per repetition (the app's camera view). Training uses 3 windows per repetition (centre + 2 random) from both camera views. The test people are not used yet.

## The ladder

| step                              | macro F1      | accuracy      | balanced accuracy   | verdict                                                              |
|:----------------------------------|:--------------|:--------------|:--------------------|:---------------------------------------------------------------------|
| B-0a most common class            | 0.097 ± 0.006 | 0.517 ± 0.050 | 0.143 ± 0.000       | floor (phase 1)                                                      |
| B-1 logistic regression           | 0.743 ± 0.045 | 0.771 ± 0.053 | 0.821 ± 0.038       | kept vs B-0a most common class: mean 0.743 vs 0.097, wins 5/5 folds  |
| B-2a random forest                | 0.846 ± 0.071 | 0.903 ± 0.028 | 0.839 ± 0.076       | kept vs B-1 logistic regression: mean 0.846 vs 0.743, wins 5/5 folds |
| B-2b LightGBM                     | 0.903 ± 0.032 | 0.937 ± 0.016 | 0.905 ± 0.040       | kept vs B-2a random forest: mean 0.903 vs 0.846, wins 5/5 folds      |
| B-2c XGBoost                      | 0.889 ± 0.044 | 0.928 ± 0.018 | 0.899 ± 0.047       | not kept vs B-2b LightGBM: mean 0.889 vs 0.903, wins 1/5 folds       |
| B-2e without dataset fingerprints | 0.893 ± 0.035 | 0.933 ± 0.018 | 0.895 ± 0.041       | not kept (macro F1 change -0.010, dataset predictors -0.013)         |

**Chosen: B-2b LightGBM.** A step is kept only if its mean macro F1 is higher, it wins in at least 4 of 5 folds and it is not more than 0.03 worse on any dataset (datasets where both models are at chance are not judged).

The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test (phase 10) and the external test on MobiPhysio phone videos give the honest numbers.

## Per class

| class              | F1            |
|:-------------------|:--------------|
| squat              | 0.950 ± 0.023 |
| sit_to_stand       | 0.907 ± 0.107 |
| shoulder_abduction | 0.915 ± 0.042 |
| shoulder_flexion   | 0.893 ± 0.047 |
| elbow_flexion      | 0.915 ± 0.037 |
| knee_extension     | 0.776 ± 0.120 |
| other              | 0.961 ± 0.011 |

## Per dataset

| group    |    n | macro_f1      | accuracy      |
|:---------|-----:|:--------------|:--------------|
| all      | 4999 | 0.903 ± 0.032 | 0.937 ± 0.016 |
| execheck |  537 | 0.915 ± 0.023 | 0.920 ± 0.024 |
| irds     | 1770 | 0.912 ± 0.033 | 0.906 ± 0.032 |
| keraal   |  408 | 0.989 ± 0.013 | 0.978 ± 0.025 |
| kimore   |  856 | 0.970 ± 0.010 | 0.969 ± 0.009 |
| uiprmd   | 1428 | 0.948 ± 0.038 | 0.961 ± 0.030 |

Per dataset, macro F1 counts only the classes that dataset has (KERAAL has only `other`).

## Confusion (share of each true class)

| true \ predicted   | squat   | sit_to_stand   | shoulder_abduction   | shoulder_flexion   | elbow_flexion   | knee_extension   | other   |
|:-------------------|:--------|:---------------|:---------------------|:-------------------|:----------------|:-----------------|:--------|
| squat              | 96 %    | 1 %            | 0 %                  | 0 %                | 0 %             | 0 %              | 3 %     |
| sit_to_stand       | 8 %     | 88 %           | 0 %                  | 0 %                | 0 %             | 0 %              | 4 %     |
| shoulder_abduction | 0 %     | 0 %            | 90 %                 | 4 %                | 0 %             | 0 %              | 5 %     |
| shoulder_flexion   | 0 %     | 0 %            | 3 %                  | 87 %               | 5 %             | 0 %              | 5 %     |
| elbow_flexion      | 1 %     | 0 %            | 0 %                  | 2 %                | 91 %            | 0 %              | 6 %     |
| knee_extension     | 0 %     | 0 %            | 0 %                  | 0 %                | 0 %             | 82 %             | 18 %    |
| other              | 0 %     | 0 %            | 1 %                  | 1 %                | 0 %             | 1 %              | 97 %    |

## The app's warning: rule against model

The simplest check the app could make: "the planned exercise's main angle moves more than 30°". The model's check: the planned exercise is the class it finds most likely.

| planned exercise   |   reps of it | rule: accepts it   | rule: accepts something else   | model: accepts it   | model: accepts something else   |
|:-------------------|-------------:|:-------------------|:-------------------------------|:--------------------|:--------------------------------|
| squat              |          543 | 97%                | 15%                            | 96%                 | 1%                              |
| sit_to_stand       |          160 | 61%                | 22%                            | 88%                 | 0%                              |
| shoulder_abduction |          625 | 95%                | 45%                            | 90%                 | 1%                              |
| shoulder_flexion   |          573 | 90%                | 46%                            | 87%                 | 1%                              |
| elbow_flexion      |          428 | 96%                | 37%                            | 91%                 | 1%                              |
| knee_extension     |           60 | 33%                | 24%                            | 82%                 | 0%                              |

*Accepts something else* is how often the warning would stay silent although the patient does another movement: lower is better.

## The dataset shortcut

Elbow flexion exists only in IRDS, knee extension only in ExeCheck and sit-to-stand only in UI-PRMD, so a model could learn *which dataset* instead of *which movement*. Second models were trained to predict the dataset from the same inputs (same folds, LightGBM, 300 trees).

- **All classes together**: balanced accuracy 0.935 ± 0.018 (chance 0.20). This mixes two things: each dataset also has its own exercises, so the movement itself gives the dataset away.
- **Within one exercise** that several datasets share, the movement is the same, so whatever tells the datasets apart is a recording fingerprint (sensor, camera, protocol, people):

| exercise           | datasets                 |   chance | dataset predictor (balanced accuracy)   | without the top 10   | its top 3 inputs                                                             |
|:-------------------|:-------------------------|---------:|:----------------------------------------|:---------------------|:-----------------------------------------------------------------------------|
| squat              | execheck, kimore, uiprmd |     0.33 | 0.935 ± 0.065                           | 0.907 ± 0.103        | shoulder_right__start, elbow_left__end, elbow_left__start                    |
| shoulder_abduction | execheck, irds, uiprmd   |     0.33 | 0.804 ± 0.134                           | 0.795 ± 0.132        | trunk_lean__speed_p95, hip_right__start, knee_right__speed_p95               |
| shoulder_flexion   | execheck, irds           |     0.5  | 1.000 ± 0.000                           | 0.999 ± 0.001        | trunk_tilt_left__speed_p95, trunk_tilt_mid__speed_p95, trunk_lean__speed_p95 |

The 10 inputs that tell datasets apart most within an exercise (gain shares added over the exercises): `trunk_tilt_left__speed_p95`, `shoulder_right__start`, `trunk_lean__speed_p95`, `elbow_left__end`, `trunk_tilt_mid__speed_p95`, `trunk_tilt_right__speed_p95`, `elbow_left__start`, `shoulder_right__speed_p95`, `elbow_right__end`, `shoulder_left__start`.

The recognition model without them: macro F1 change -0.010; the within-exercise dataset predictors change by -0.013 on average.

Rule (agreed on 13 Nov 2026): the inputs are dropped only if that costs less than 0.01 macro F1 **and** lowers the dataset predictors by at least 0.05; dropping inputs that remove no fingerprint costs accuracy and gains nothing. -> **kept**: the fingerprints stay without them, so dropping them buys nothing.

If the within-exercise predictors stay far above chance without these inputs, the fingerprints are spread over many inputs and cannot be removed by dropping a few: then the external test on phone videos (MobiPhysio, phase 10) is the real check.

Where the `other` repetitions of each dataset go (a dataset shortcut would send one dataset's `other` to the class only that dataset has):

| dataset   | squat   | sit_to_stand   | shoulder_abduction   | shoulder_flexion   | elbow_flexion   | knee_extension   | other   |
|:----------|:--------|:---------------|:---------------------|:-------------------|:----------------|:-----------------|:--------|
| execheck  | 0 %     | 0 %            | 2 %                  | 1 %                | 0 %             | 6 %              | 91 %    |
| irds      | 1 %     | 0 %            | 0 %                  | 0 %                | 0 %             | 0 %              | 98 %    |
| keraal    | 0 %     | 0 %            | 1 %                  | 1 %                | 0 %             | 0 %              | 96 %    |
| kimore    | 1 %     | 0 %            | 0 %                  | 1 %                | 0 %             | 0 %              | 98 %    |
| uiprmd    | 0 %     | 1 %            | 1 %                  | 0 %                | 0 %             | 0 %              | 98 %    |

## Look-alike exercises

Left out of training on purpose; here is what the model calls them (people of the validation folds):

| look-alike exercise               | squat   | sit_to_stand   | shoulder_abduction   | shoulder_flexion   | elbow_flexion   | knee_extension   | other   |
|:----------------------------------|:--------|:---------------|:---------------------|:-------------------|:----------------|:-----------------|:--------|
| execheck side_step_squat          | 2 %     | 0 %            | 0 %                  | 0 %                | 0 %             | 0 %              | 98 %    |
| irds shoulder_forward_elevation   | 1 %     | 1 %            | 15 %                 | 55 %               | 2 %             | 0 %              | 26 %    |
| kimore lifting_of_the_arms        | 8 %     | 0 %            | 5 %                  | 64 %               | 0 %             | 0 %              | 23 %    |
| uiprmd standing_shoulder_scaption | 0 %     | 0 %            | 65 %                 | 11 %               | 1 %             | 0 %              | 23 %    |

## Accuracy by camera view

Every view of the validation people's repetitions (the model never sees the view as an input):

| exercise           | camera view   |   reps | recognised   |
|:-------------------|:--------------|-------:|:-------------|
| elbow_flexion      | front         |    428 | 94%          |
| elbow_flexion      | side          |    428 | 91%          |
| knee_extension     | front         |     60 | 73%          |
| knee_extension     | side          |     60 | 82%          |
| shoulder_abduction | front         |    625 | 90%          |
| shoulder_abduction | side          |    625 | 84%          |
| shoulder_flexion   | front         |    573 | 77%          |
| shoulder_flexion   | side          |    573 | 87%          |
| sit_to_stand       | front         |    160 | 88%          |
| sit_to_stand       | side          |    160 | 79%          |
| squat              | front         |    543 | 91%          |
| squat              | side          |    543 | 96%          |

## What the model looks at

| input                     | share of importance   |
|:--------------------------|:----------------------|
| shoulder_left__max        | 6.0%                  |
| hip_width__speed_p95      | 5.3%                  |
| trunk_tilt_mid__speed_p95 | 4.6%                  |
| shoulder_left__end        | 4.6%                  |
| knee_left__speed_p95      | 3.2%                  |
| knee_right__std           | 3.1%                  |
| elbow_right__mean         | 3.0%                  |
| hip_left__speed_p95       | 2.7%                  |
| shoulder_left__min        | 2.7%                  |
| shoulder_left__mean       | 2.5%                  |
| shoulder_right__mean      | 2.0%                  |
| elbow_right__max          | 1.9%                  |
| shoulder_left__range      | 1.9%                  |
| shoulder_right__max       | 1.8%                  |
| knee_left__std            | 1.8%                  |
| elbow_right__min          | 1.6%                  |
| elbow_right__start        | 1.5%                  |
| elbow_left__mean          | 1.4%                  |
| knee_left__min            | 1.4%                  |
| knee_right__speed_p95     | 1.3%                  |

## Settings

| step                    | settings                                                                                                                                                                                                                    |
|:------------------------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| B-1 logistic regression | {"C": 1.0}                                                                                                                                                                                                                  |
| B-2a random forest      | {"max_depth": null, "min_samples_leaf": 5, "max_features": "sqrt"}                                                                                                                                                          |
| B-2b LightGBM           | {"num_leaves": 56, "learning_rate": 0.0557160906153947, "n_estimators": 750, "min_child_samples": 49, "colsample_bytree": 0.7254750787346582, "subsample": 0.7795833894246506, "reg_lambda": 2.4194049571471}               |
| B-2c XGBoost            | {"max_depth": 7, "learning_rate": 0.0422514999535132, "n_estimators": 400, "subsample": 0.732711189350948, "colsample_bytree": 0.8408052745938399, "min_child_weight": 2.2057612734883554, "reg_lambda": 1.988507161837727} |

Saved in `models/artifacts/recognition/` (not in git): the windows, the tuning trials, `params.json` and the chosen model fitted on all training people (`model_b_classic.joblib`).
