# Phase 1 (FOUNDATIONS) report

Made by `python -m models.foundations`.

## Checks

**All checks passed.**

- every repetition has exactly one measured row (the app's camera view); mirror copies have none
- every ExeCheck mirror copy has its original in the same split and fold
- training people have a fold 0-4, test people none; no person is in train and validation of a fold
- model inputs pass the allow-list (184 summary features + `n_frames`, `duration_s` + `family`, `cam`)
- camera views agree with the app's exercise library; look-alikes are never in an app-exercise class

## The tables

| Table                    |   Rows (rep x view) |   Repetitions |   Measured rows |   Mirror copies |   People |
|:-------------------------|--------------------:|--------------:|----------------:|----------------:|---------:|
| rep_labelled (model A)   |               12065 |          6302 |            5605 |             697 |       62 |
| rep_unlabelled (model B) |               15449 |          8193 |            7496 |             697 |      183 |

- **Rows** are one repetition seen from one camera view: the 3D datasets have a front and a side view of every repetition, the video datasets one real view.
- **Measured rows**: the one row per repetition that counts when measuring (the camera view the app uses for that exercise; front for exercises the app does not have). Training uses all rows.

### Camera view per exercise

| exercise           | app camera view   | library.py   |
|:-------------------|:------------------|:-------------|
| squat              | side              | side         |
| sit_to_stand       | front             | front        |
| shoulder_abduction | front             | front        |
| shoulder_flexion   | side              | side         |
| elbow_flexion      | side              | side         |
| knee_extension     | side              | side         |
| other              | front             | -            |

The pipeline's `app_camera_view` column is empty for shoulder flexion, sit-to-stand and knee extension, so these views come from the app's library (`backend/app/seed/library.py`).

## Model A data: correct / incorrect repetitions

Mirror copies included (ExeCheck: half of its repetitions).

### Per dataset

| dataset   | train: correct / incorrect   |   train people | test: correct / incorrect   |   test people |
|:----------|:-----------------------------|---------------:|:----------------------------|--------------:|
| execheck  | 594 / 600                    |              6 | 100 / 100                   |             1 |
| irds      | 1644 / 333                   |             24 | 320 / 87                    |             5 |
| keraal    | 115 / 222                    |             13 | 60 / 142                    |             3 |
| uiprmd    | 800 / 788                    |              8 | 200 / 197                   |             2 |

### Per app exercise

| family             | train: correct / incorrect   |   train people | test: correct / incorrect   |   test people |
|:-------------------|:-----------------------------|---------------:|:----------------------------|--------------:|
| squat              | 140 / 140                    |             14 | 30 / 30                     |             3 |
| sit_to_stand       | 80 / 80                      |              8 | 20 / 20                     |             2 |
| shoulder_abduction | 490 / 195                    |             37 | 95 / 48                     |             8 |
| shoulder_flexion   | 436 / 197                    |             29 | 62 / 48                     |             5 |
| elbow_flexion      | 369 / 59                     |             23 | 65 / 15                     |             4 |
| knee_extension     | 60 / 60                      |              6 | 10 / 10                     |             1 |
| other              | 1578 / 1212                  |             49 | 398 / 355                   |            11 |

`sit_to_stand` comes only from UI-PRMD and `knee_extension` only from ExeCheck leg extension (a stand-in for the app's seated exercise).

## Model B data: exercise classes

| class                   |   train |   test (internal) |   MobiPhysio (external) | datasets                                           |
|:------------------------|--------:|------------------:|------------------------:|:---------------------------------------------------|
| squat                   |     603 |               129 |                       0 | execheck, kimore, uiprmd                           |
| sit_to_stand            |     160 |                40 |                       0 | uiprmd                                             |
| shoulder_abduction      |     685 |               143 |                     251 | execheck, irds, mobiphysio, uiprmd                 |
| shoulder_flexion        |     633 |               111 |                       0 | execheck, irds                                     |
| elbow_flexion           |     428 |                80 |                       0 | irds                                               |
| knee_extension          |     120 |                20 |                       0 | execheck                                           |
| other                   |    2907 |               794 |                      74 | execheck, irds, keraal, kimore, mobiphysio, uiprmd |
| (look-alikes, left out) |     844 |               171 |                       0 | execheck, irds, kimore, uiprmd                     |

Look-alikes (IRDS shoulder forward elevation, UI-PRMD shoulder scaption, KIMORE lifting of the arms, ExeCheck side-step squat) are left out of training and checked separately.

## Folds

Measured validation repetitions per fold (people in brackets), model A table:

| dataset   | fold 0   | fold 1   | fold 2   | fold 3   | fold 4   |
|:----------|:---------|:---------|:---------|:---------|:---------|
| execheck  | 200 (2)  | 100 (1)  | 100 (1)  | 100 (1)  | 97 (1)   |
| irds      | 370 (5)  | 399 (5)  | 462 (5)  | 319 (4)  | 427 (5)  |
| keraal    | 27 (3)   | 209 (3)  | 52 (3)   | 30 (2)   | 19 (2)   |
| uiprmd    | 399 (2)  | 391 (2)  | 398 (2)  | 200 (1)  | 200 (1)  |

KERAAL's folds are very uneven (one person holds most of a fold): read KERAAL fold scores with care.

## Missing values

A summary value is missing when its angle was never reliable in the repetition (the limb was not visible enough). Tree models handle them; other models need imputation inside each fold.

| dataset   |   mean % of summary values missing |
|:----------|-----------------------------------:|
| execheck  |                                0.1 |
| irds      |                                2.7 |
| keraal    |                                0   |
| uiprmd    |                                2   |

| feature              |   % missing (training rows) |
|:---------------------|----------------------------:|
| knee_left__speed_p95 |                         4.6 |
| hip_left__speed_p95  |                         4.6 |
| hip_left__end        |                         4.5 |
| hip_left__max        |                         4.5 |
| hip_left__start      |                         4.5 |
| hip_left__min        |                         4.5 |
| hip_left__range      |                         4.5 |
| hip_left__std        |                         4.5 |

## Dummy baselines

Measured with the same 5 person-grouped folds every model will use (mean ± sd over the folds).

### Model A (positive class = incorrect)

| group    |    n | A-0a always correct: f1   | A-0b always incorrect: f1   |
|:---------|-----:|:--------------------------|:----------------------------|
| all      | 4499 | 0.000 ± 0.000             | 0.524 ± 0.059               |
| execheck |  597 | 0.000 ± 0.000             | 0.669 ± 0.006               |
| irds     | 1977 | 0.000 ± 0.000             | 0.276 ± 0.096               |
| keraal   |  337 | 0.000 ± 0.000             | 0.748 ± 0.123               |
| uiprmd   | 1588 | 0.000 ± 0.000             | 0.664 ± 0.004               |

- **always correct** gets F1 0: the metric cannot be fooled by predicting the common class.
- **always incorrect** gets the F1 any model gets for free. It is high where most repetitions are incorrect (KERAAL). A real model has to beat it clearly, and balanced accuracy and PR-AUC are reported next to F1.

F1 of *always incorrect* per app exercise:

| group              |    n | A-0b always incorrect: f1   |
|:-------------------|-----:|:----------------------------|
| all                | 4499 | 0.524 ± 0.059               |
| elbow_flexion      |  428 | 0.210 ± 0.165               |
| knee_extension     |   60 | 0.667 ± 0.000               |
| other              | 2433 | 0.582 ± 0.053               |
| shoulder_abduction |  625 | 0.411 ± 0.060               |
| shoulder_flexion   |  573 | 0.409 ± 0.129               |
| sit_to_stand       |  160 | 0.667 ± 0.000               |
| squat              |  220 | 0.667 ± 0.000               |

### Model B (7 classes)

| group    |    n | B-0a most common class: macro_f1   |
|:---------|-----:|:-----------------------------------|
| all      | 4999 | 0.097 ± 0.006                      |
| execheck |  537 | 0.142 ± 0.001                      |
| irds     | 1770 | 0.097 ± 0.008                      |
| keraal   |  408 | 1.000 ± 0.000                      |
| kimore   |  856 | 0.383 ± 0.010                      |
| uiprmd   | 1428 | 0.200 ± 0.001                      |

The most common class is `other`, so its macro F1 is only that class's F1 divided by 7. Per dataset, macro F1 counts only the classes that dataset has: KERAAL has only `other`, so always answering `other` is perfect there - per-dataset numbers of model B must be read with the class table above.
