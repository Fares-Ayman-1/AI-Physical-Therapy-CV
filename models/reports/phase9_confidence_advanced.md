# Phase 9, part 1 (MODEL E, MOVEMENT CONFIDENCE, ADVANCED) report

Made by `python -m models.confidence.advanced` in 8 minutes.

The sequence steps of the guide (05 §5, steps 3 and 4) on the same data, tests and folds as phase 5 (`models/reports/phase5_confidence_simple.md`): normal reps = verified correct reps of the training people plus KIMORE's healthy-expert squats; three tests (incorrect reps of the same exercise, other exercises, tracking failures); ROC-AUC per exercise, averaged; the ladder's number is the mean of the three tests. A step is kept only with a higher mean that wins in at least 4 of the 5 folds. The test people wait for phase 10.

## The steps

- **E-1b** is phase 5's chosen detector, measured again here (the step to beat).
- **E-3a, sequence autoencoder**: one network for the 6 exercises, the exercise as an input of the encoder and the decoder. The whole rep resampled to 64 frames (the 32 frame channels) is squeezed through 16 numbers and rebuilt; trained on normal reps only, as a denoising autoencoder (input noise 0.02 on the scaled values, tempo +-10 %, uneven speed, 5 % crop; no hidden joints). Score = the rebuild error of the reliable angle and speed values, the 8 trunk channels and the 8 "was missing" masks. 3 seeds averaged; early stopping on the normal reps of one training fold.
- **E-4a, model A's learned space**: phase 4's chosen 1D-CNN for model A (128 channels), trained per fold on the training people's labelled reps (correct and incorrect, as in phase 4); a rep's embedding = the average and maximum over time of its last block (256 numbers); then the Mahalanobis + residual detector of step 1 per exercise on the normal reps' embeddings. Model A has seen the incorrect reps of the training people, so its space knows what "incorrect" looks like; the validation people are never seen.
- **E-3b / E-4b**: the sequence score + E-1b, each divided by its median on the training people's normal reps of the exercise.

Check of the broken-rep sequences: the unbroken copies of 1535 reps, made from the joints again, have the same length as the pipeline's sequences for 1535 of them; largest difference 0.

Settings tried for E-4 (the best one represents the step; chosen on the same folds, so slightly optimistic):

| step                                                    | mean ROC-AUC (3 tests)   |
|:--------------------------------------------------------|:-------------------------|
| E-4a distance in model A's learned space, 10 components | 0.864 ± 0.019            |
| E-4a distance in model A's learned space, 15 components | 0.869 ± 0.017            |
| E-4a distance in model A's learned space, 20 components | 0.872 ± 0.017            |
| E-4b model A's space + E-1b, 10 components              | 0.899 ± 0.018            |
| E-4b model A's space + E-1b, 15 components              | 0.900 ± 0.017            |
| E-4b model A's space + E-1b, 20 components              | 0.900 ± 0.016            |

## The ladder

| step                                                            | mean ROC-AUC (3 tests)   | vs incorrect reps   | vs other exercises   | vs tracking failures   | verdict                                               |
|:----------------------------------------------------------------|:-------------------------|:--------------------|:---------------------|:-----------------------|:------------------------------------------------------|
| E-1b Mahalanobis + residual on the summaries (phase 5's choice) | 0.873 ± 0.022            | 0.809 ± 0.046       | 0.979 ± 0.008        | 0.830 ± 0.023          | the step to beat                                      |
| E-3a sequence autoencoder                                       | 0.787 ± 0.057            | 0.698 ± 0.104       | 0.767 ± 0.057        | 0.895 ± 0.017          | not kept vs E-1b: mean 0.787 vs 0.873, wins 0/5 folds |
| E-3b autoencoder + E-1b                                         | 0.888 ± 0.022            | 0.796 ± 0.041       | 0.974 ± 0.007        | 0.894 ± 0.024          | kept vs E-1b: mean 0.888 vs 0.873, wins 5/5 folds     |
| E-4a distance in model A's learned space, 20 components         | 0.872 ± 0.017            | 0.750 ± 0.050       | 0.973 ± 0.007        | 0.894 ± 0.010          | not kept vs E-3b: mean 0.872 vs 0.888, wins 0/5 folds |
| E-4b model A's space + E-1b, 20 components                      | 0.900 ± 0.016            | 0.813 ± 0.049       | 0.984 ± 0.007        | 0.905 ± 0.009          | kept vs E-3b: mean 0.900 vs 0.888, wins 5/5 folds     |

**Chosen: E-4b model A's space + E-1b, 20 components.**

## Mean ROC-AUC of the three tests per exercise

| step   |   squat |   sit_to_stand |   shoulder_abduction |   shoulder_flexion |   elbow_flexion |   knee_extension |
|:-------|--------:|---------------:|---------------------:|-------------------:|----------------:|-----------------:|
| E-1b   |   0.752 |          0.923 |                0.851 |              0.87  |           0.896 |            0.924 |
| E-3a   |   0.611 |          0.826 |                0.804 |              0.869 |           0.834 |            0.756 |
| E-3b   |   0.75  |          0.925 |                0.845 |              0.919 |           0.894 |            0.955 |
| E-4a   |   0.752 |          0.898 |                0.892 |              0.922 |           0.853 |            0.898 |
| E-4b   |   0.756 |          0.929 |                0.883 |              0.928 |           0.912 |            0.976 |

## Per kind of tracking failure (ROC-AUC, mean of the exercises)

| step   |   jitter |   frozen |   swap |   jump |   legs_missing |
|:-------|---------:|---------:|-------:|-------:|---------------:|
| E-1b   |        1 |    0.77  |  0.801 |  0.871 |          0.707 |
| E-3a   |        1 |    0.77  |  0.897 |  0.922 |          0.884 |
| E-3b   |        1 |    0.802 |  0.918 |  0.925 |          0.827 |
| E-4a   |        1 |    0.813 |  0.855 |  0.897 |          0.904 |
| E-4b   |        1 |    0.818 |  0.903 |  0.91  |          0.893 |

## Per exercise (chosen)

| exercise           | vs incorrect reps   | vs other exercises   | vs tracking failures   |
|:-------------------|:--------------------|:---------------------|:-----------------------|
| squat              | 0.576 ± 0.114       | 0.970 ± 0.053        | 0.778 ± 0.016          |
| sit_to_stand       | 0.879 ± 0.185       | 0.996 ± 0.008        | 0.911 ± 0.048          |
| shoulder_abduction | 0.786 ± 0.078       | 0.971 ± 0.033        | 0.891 ± 0.015          |
| shoulder_flexion   | 0.817 ± 0.145       | 0.988 ± 0.010        | 0.979 ± 0.011          |
| elbow_flexion      | 0.817 ± 0.147       | 0.985 ± 0.010        | 0.933 ± 0.027          |
| knee_extension     | 1.000 ± 0.000       | 0.991 ± 0.012        | 0.937 ± 0.070          |

## The alert on sessions (chosen step)

As in phase 5: alert when at least 50% of a 10-rep session have a confidence of 0.2 or less; the mapping puts the given share of normal reps at 0.2 or less.

| normal reps at confidence <= 0.2   | normal sessions (false alarms)   | incorrect   | another exercise   | tracking failures   |
|:-----------------------------------|:---------------------------------|:------------|:-------------------|:--------------------|
| 20%                                | 25.6% of 164                     | 52.1% of 73 | 98.6% of 2972      | 85.9% of 820        |
| 10%                                | 10.4% of 164                     | 42.5% of 73 | 96.4% of 2972      | 82.4% of 820        |
| 5%                                 | 6.1% of 164                      | 34.2% of 73 | 88.7% of 2972      | 79.0% of 820        |
| 3%                                 | 4.3% of 164                      | 24.7% of 73 | 83.7% of 2972      | 76.1% of 820        |
| 2%                                 | 3.7% of 164                      | 24.7% of 73 | 77.8% of 2972      | 70.4% of 820        |
| 1%                                 | 3.7% of 164                      | 16.4% of 73 | 69.4% of 2972      | 61.1% of 820        |

**Mapping: 3% of normal reps at 0.2 or less** (the largest share that keeps false alarms under 5%).

| sessions of                   | fires         | aim    |
|:------------------------------|:--------------|:-------|
| normal reps (false alarms)    | 4.3% of 164   | < 5%   |
| incorrect reps                | 24.7% of 73   | report |
| another exercise              | 83.7% of 2972 | >= 90% |
| tracking failures (all kinds) | 76.1% of 820  | >= 90% |
| jitter                        | 100.0% of 164 |        |
| frozen                        | 53.0% of 164  |        |
| swap                          | 75.6% of 164  |        |
| jump                          | 84.8% of 164  |        |
| legs_missing                  | 67.1% of 164  |        |

## Does one dataset always look unusual? (normal reps, plain percentile confidence)

| family             | dataset   |   reps |   median_confidence |   share_at_or_below_0_2 |
|:-------------------|:----------|-------:|--------------------:|------------------------:|
| elbow_flexion      | irds      |    369 |               0.532 |                   0.266 |
| knee_extension     | execheck  |     30 |               0.555 |                   0.333 |
| shoulder_abduction | execheck  |     30 |               0.598 |                   0     |
| shoulder_abduction | irds      |    350 |               0.414 |                   0.28  |
| shoulder_abduction | uiprmd    |     80 |               0.817 |                   0     |
| shoulder_flexion   | execheck  |     30 |               0.421 |                   0.267 |
| shoulder_flexion   | irds      |    376 |               0.514 |                   0.191 |
| sit_to_stand       | uiprmd    |     80 |               0.545 |                   0.375 |
| squat              | execheck  |     30 |               0.374 |                   0.3   |
| squat              | kimore    |     80 |               0.302 |                   0.288 |
| squat              | uiprmd    |     80 |               0.758 |                   0.062 |

## Real patients (KIMORE squats)

| KIMORE group   | group               |   people |   reps |   median_confidence |   share_at_or_below_0_2 |
|:---------------|:--------------------|---------:|-------:|--------------------:|------------------------:|
| B              | back pain           |        6 |     27 |               0.45  |                   0.222 |
| E              | healthy, expert     |       14 |     80 |               0.424 |                   0.025 |
| NE             | healthy, not expert |       22 |    114 |               0.421 |                   0.035 |
| P              | Parkinson's         |       13 |     62 |               0.388 |                   0.032 |
| S              | stroke              |        8 |     40 |               0.269 |                   0.05  |

## Training

|   fold | model          |   seed 0 |   seed 1 |   seed 2 |
|-------:|:---------------|---------:|---------:|---------:|
|      0 | autoencoder    |      152 |      151 |      169 |
|      0 | model A 1D-CNN |        8 |      nan |      nan |
|      1 | autoencoder    |      136 |      134 |      126 |
|      1 | model A 1D-CNN |        4 |      nan |      nan |
|      2 | autoencoder    |      153 |      162 |      133 |
|      2 | model A 1D-CNN |        8 |      nan |      nan |
|      3 | autoencoder    |      131 |      125 |      128 |
|      3 | model A 1D-CNN |        3 |      nan |      nan |
|      4 | autoencoder    |      119 |       87 |      118 |
|      4 | model A 1D-CNN |        7 |      nan |      nan |

Best epochs per fold and seed (autoencoder: at most 200 epochs, patience 20).

## What is saved

The chosen step fitted on all training people, with its held-out normal scores (the confidence table), in `models/artifacts/confidence_advanced/model_e_advanced.joblib` (not in git). It is not exported to ONNX yet: the app still runs phase 5's model E (bundle models-2026-11-13).

## What it would cost in the app

The guide expects step 4 to cost nothing extra when model A runs anyway. Here it does cost: the app's model A is the LightGBM model (phase 2, chosen again in phase 6), not the 1D-CNN, so E-4 needs the 1D-CNN (about 289,000 numbers) and the frame sequence of every rep in the browser, on top of the summaries that E-1b reads. E-3 needs the autoencoder instead. Whether that is worth it is a phase 11 decision; phase 5's detector keeps running until then.

## Not done here

- The final test on the test people and the team's own phone videos: phase 10.
- ONNX export of a sequence step and its time per rep in the browser: only if it is chosen, in phase 11.
- Model B's learned space (an exercise-recognition embedding) was not tried; model A's is the guide's step 4.
