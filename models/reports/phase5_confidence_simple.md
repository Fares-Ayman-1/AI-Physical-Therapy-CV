# Phase 5, part 1 (MODEL E, MOVEMENT CONFIDENCE, SIMPLE) report

Made by `python -m models.confidence.simple` in 1 minutes.

Model E gives every finished rep a confidence from 0 to 1: how much it looks like a normal, good rep of the planned exercise. It learns from normal reps only (verified correct reps, plus KIMORE's healthy-expert squats) and never sees an unusual rep while training. One detector per app exercise, on the 184 summary numbers and the duration of the rep, fitted on the camera view the app uses for that exercise. Only the training people are used; the test people wait for phase 10.

| exercise           |   normal reps (measured) |   normal training rows (app view, with mirror copies) |   people |
|:-------------------|-------------------------:|------------------------------------------------------:|---------:|
| squat              |                      190 |                                                   220 |       28 |
| sit_to_stand       |                       80 |                                                    80 |        8 |
| shoulder_abduction |                      460 |                                                   490 |       37 |
| shoulder_flexion   |                      406 |                                                   436 |       28 |
| elbow_flexion      |                      369 |                                                   369 |       23 |
| knee_extension     |                       30 |                                                    60 |        6 |

Knee extension has very few normal reps (one ExeCheck stand-in exercise, 6 people), so its numbers are the noisiest.

## The tests

Every number is measured on the validation people of each of the 5 folds. Three kinds of unusual reps:

- **incorrect reps** of the same exercise (labelled by the datasets);
- **other exercises**: every rep of a different exercise, seen from the planned exercise's camera view (look-alike exercises are left out, as in model B);
- **tracking failures**: the validation people's normal reps broken on purpose, in 5 ways (`models/confidence/failures.py`): jitter of 0.15 torso lengths in every frame, the most-moving joint frozen, left and right swapped for the middle of the rep, one joint jumping away for 5-15 frames, and the legs missing. The broken reps go through the pipeline's own feature code; the unbroken copies reproduce the pipeline's summaries exactly.

Each test's ROC-AUC is computed per exercise and averaged; the ladder's number is the mean of the three tests. A step is kept only if it has a higher mean and wins in at least 4 of the 5 folds.

## The ladder

Settings tried inside a step (the best one represents the step):

| step                                       | mean ROC-AUC (3 tests)   |
|:-------------------------------------------|:-------------------------|
| E-1a Mahalanobis, 10 components            | 0.817 ± 0.018            |
| E-1a Mahalanobis, 15 components            | 0.833 ± 0.023            |
| E-1a Mahalanobis, 20 components            | 0.844 ± 0.024            |
| E-1b Mahalanobis + residual, 10 components | 0.864 ± 0.021            |
| E-1b Mahalanobis + residual, 15 components | 0.869 ± 0.022            |
| E-1b Mahalanobis + residual, 20 components | 0.873 ± 0.022            |
| E-2a Isolation Forest                      | 0.804 ± 0.026            |
| E-2b k-NN distance, k = 5                  | 0.870 ± 0.020            |
| E-2b k-NN distance, k = 10                 | 0.869 ± 0.020            |

| step                                       | mean ROC-AUC (3 tests)   | vs incorrect reps   | vs other exercises   | vs tracking failures   | verdict                                                                                     |
|:-------------------------------------------|:-------------------------|:--------------------|:---------------------|:-----------------------|:--------------------------------------------------------------------------------------------|
| E-1a Mahalanobis, 20 components            | 0.844 ± 0.024            | 0.763 ± 0.050       | 0.972 ± 0.008        | 0.797 ± 0.020          | the first step                                                                              |
| E-1b Mahalanobis + residual, 20 components | 0.873 ± 0.022            | 0.809 ± 0.046       | 0.979 ± 0.008        | 0.830 ± 0.023          | kept vs E-1a Mahalanobis, 20 components: mean 0.873 vs 0.844, wins 5/5 folds                |
| E-2a Isolation Forest                      | 0.804 ± 0.026            | 0.760 ± 0.051       | 0.943 ± 0.013        | 0.708 ± 0.021          | not kept vs E-1b Mahalanobis + residual, 20 components: mean 0.804 vs 0.873, wins 0/5 folds |
| E-2b k-NN distance, k = 5                  | 0.870 ± 0.020            | 0.795 ± 0.040       | 0.979 ± 0.007        | 0.836 ± 0.020          | not kept vs E-1b Mahalanobis + residual, 20 components: mean 0.870 vs 0.873, wins 1/5 folds |

**Chosen: E-1b Mahalanobis + residual, 20 components.**

## Per exercise (chosen)

| exercise           | vs incorrect reps   | vs other exercises   | vs tracking failures   |
|:-------------------|:--------------------|:---------------------|:-----------------------|
| squat              | 0.583 ± 0.114       | 0.971 ± 0.052        | 0.760 ± 0.016          |
| sit_to_stand       | 0.901 ± 0.160       | 0.993 ± 0.009        | 0.875 ± 0.069          |
| shoulder_abduction | 0.724 ± 0.094       | 0.965 ± 0.025        | 0.864 ± 0.017          |
| shoulder_flexion   | 0.755 ± 0.181       | 0.969 ± 0.026        | 0.886 ± 0.056          |
| elbow_flexion      | 0.889 ± 0.062       | 0.981 ± 0.014        | 0.819 ± 0.050          |
| knee_extension     | 1.000 ± 0.000       | 0.995 ± 0.008        | 0.776 ± 0.059          |

## Per kind of tracking failure (chosen)

| tracking failure   | ROC-AUC (mean of exercises)   |
|:-------------------|:------------------------------|
| jitter             | 1.000 ± 0.000                 |
| frozen             | 0.770 ± 0.034                 |
| swap               | 0.801 ± 0.017                 |
| jump               | 0.871 ± 0.031                 |
| legs_missing       | 0.707 ± 0.102                 |

## From score to confidence

Confidence = the share of held-out normal reps of the exercise that look less normal than the rep. Here it is cross-fitted: a validation rep of fold k is compared with the normal reps of the other 4 folds, each scored by its own fold's detector, so no rep is compared with itself. By construction about 20 % of normal reps get a confidence of 0.2 or less.

![confidence](figures/phase5_confidence.png)

## The alert on sessions

The app's rule: alert when at least 50% of a session's reps have a confidence of 0.2 or less. Sessions here = one person's reps of one exercise in chunks of 10 (a last chunk of at least 5 counts too). The reps of one person are alike, so a person whose normal style is unusual gets many low reps in one session: the plain percentile mapping fires far more often than independent reps would. Guide 05 §7.2: change the mapping, not the physiotherapist's rule. The mapping below puts only the given share of normal reps at a confidence of 0.2 or less (below that point the scale is linear, above it stretched linearly to 1; the order of the reps never changes):

| normal reps at confidence <= 0.2   | normal sessions (false alarms)   | incorrect   | another exercise   | tracking failures   |
|:-----------------------------------|:---------------------------------|:------------|:-------------------|:--------------------|
| 20% (plain percentile)             | 22.6% of 164                     | 54.8% of 73 | 98.0% of 2972      | 77.4% of 820        |
| 10%                                | 11.6% of 164                     | 43.8% of 73 | 96.0% of 2972      | 71.8% of 820        |
| 5%                                 | 6.1% of 164                      | 31.5% of 73 | 86.2% of 2972      | 64.6% of 820        |
| 3%                                 | 4.3% of 164                      | 23.3% of 73 | 81.8% of 2972      | 60.7% of 820        |
| 2%                                 | 4.3% of 164                      | 20.5% of 73 | 79.6% of 2972      | 58.9% of 820        |
| 1%                                 | 4.3% of 164                      | 19.2% of 73 | 68.9% of 2972      | 48.4% of 820        |

**Chosen: 3% of normal reps at 0.2 or less** (the largest share that keeps false alarms under 5%).
Each step down trades false alarms for missed failures; the physiotherapist should see this table.

With the chosen mapping:

| sessions of                   | fires         | aim    |
|:------------------------------|:--------------|:-------|
| normal reps (false alarms)    | 4.3% of 164   | < 5%   |
| incorrect reps                | 23.3% of 73   | report |
| another exercise              | 81.8% of 2972 | >= 90% |
| tracking failures (all kinds) | 60.7% of 820  | >= 90% |
| jitter                        | 100.0% of 164 |        |
| frozen                        | 38.4% of 164  |        |
| swap                          | 42.7% of 164  |        |
| jump                          | 67.1% of 164  |        |
| legs_missing                  | 55.5% of 164  |        |

## Does one dataset always look unusual? (normal reps, plain percentile confidence)

If the model had learned a dataset's recording style, that dataset's normal reps would get a confidence of 0.2 or less much more often than the expected 20 %.

| family             | dataset   |   reps |   median_confidence |   share_at_or_below_0_2 |
|:-------------------|:----------|-------:|--------------------:|------------------------:|
| elbow_flexion      | irds      |    369 |               0.513 |                   0.225 |
| knee_extension     | execheck  |     30 |               0.54  |                   0.267 |
| shoulder_abduction | execheck  |     30 |               0.582 |                   0     |
| shoulder_abduction | irds      |    350 |               0.397 |                   0.269 |
| shoulder_abduction | uiprmd    |     80 |               0.755 |                   0     |
| shoulder_flexion   | execheck  |     30 |               0.546 |                   0.133 |
| shoulder_flexion   | irds      |    376 |               0.48  |                   0.215 |
| sit_to_stand       | uiprmd    |     80 |               0.55  |                   0.325 |
| squat              | execheck  |     30 |               0.32  |                   0.333 |
| squat              | kimore    |     80 |               0.339 |                   0.312 |
| squat              | uiprmd    |     80 |               0.778 |                   0.05  |

## Real patients (KIMORE squats)

KIMORE's squats of every group, scored by the squat detector (the expert group's reps are also normal training reps of the other folds). Patients are expected to look less normal; that is why the alert needs half a session and a therapist reads it. Chosen mapping: about 3% of normal reps are expected at 0.2 or less.

| KIMORE group   | group               |   people |   reps |   median_confidence |   share_at_or_below_0_2 |
|:---------------|:--------------------|---------:|-------:|--------------------:|------------------------:|
| B              | back pain           |        6 |     27 |               0.43  |                   0.222 |
| E              | healthy, expert     |       14 |     80 |               0.455 |                   0.012 |
| NE             | healthy, not expert |       22 |    114 |               0.436 |                   0.044 |
| P              | Parkinson's         |       13 |     62 |               0.448 |                   0.032 |
| S              | stroke              |        8 |     40 |               0.327 |                   0.05  |

## What is saved

The chosen detectors, fitted on all training people, and each exercise's table of held-out normal scores (the confidence mapping) in `models/artifacts/confidence/model_e.joblib` (not in git). The held-out scores come from the fold detectors (each fitted on 4 of the 5 folds); the final detector is fitted on all 5, so its scores can be slightly lower (more normal) for the same rep. The ONNX export is part 2 of this phase (`models/reports/phase5_export.md`).

## Not done here

- Step 3 (sequence autoencoder) and step 4 (distance in model A's learned space): phase 9.
- The final test on the test people and the team's own videos: phase 10.
- Light noise / time-warp augmentation of the normal reps (guide 05 §6): the summary-feature detectors here are fitted on the reps as they are.
- The app has no per-rep confidence field yet (guide 08 §4, item 3): the alert stays off until phase 11.
