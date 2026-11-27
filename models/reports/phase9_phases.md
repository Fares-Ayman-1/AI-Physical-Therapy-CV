# Phase 9, part 2 (MODEL F1, MOVEMENT PHASES) report

Made by `python -m models.phases.phases` in 5 minutes.

Every frame of a rep gets one of 4 phases: rest, going (towards the peak), hold, returning. No dataset labels phases, so the labels are made by rules on the exercise's main angle (`models/phases/labels.py`: knee, hip, shoulder or elbow as in the app's rules; the side that moves more; smoothed over 5 frames; rest / hold = within 10% of the start / peak and slower than 0.5 x the range per second). Reps whose main angle moves less than 15 degrees get no labels.

| exercise           |   reps |   labelled |   rest |   going |   hold |   returning |   changes per rep |
|:-------------------|-------:|-----------:|-------:|--------:|-------:|------------:|------------------:|
| elbow_flexion      |    856 |        847 |   0.19 |    0.29 |   0.25 |        0.27 |              4    |
| knee_extension     |    240 |         90 |   0.25 |    0.26 |   0.03 |        0.46 |              9.29 |
| shoulder_abduction |   1370 |       1329 |   0.23 |    0.26 |   0.26 |        0.26 |              4.08 |
| shoulder_flexion   |   1266 |       1235 |   0.21 |    0.28 |   0.24 |        0.27 |              4.32 |
| sit_to_stand       |    320 |        298 |   0.24 |    0.31 |   0.2  |        0.26 |              4.69 |
| squat              |   1206 |       1108 |   0.18 |    0.37 |   0.13 |        0.32 |              3.83 |

Share of frames per phase, and how often the phase changes per rep in the rule labels (rest-going-hold-returning-rest = 4).

## The tests

Person-grouped 5 folds of the training people; one training fold holds the early-stopping people. Both networks look only at past frames (they could run live); they are trained on the rule labels with strong noise (0-6 degrees on the angles, lost frames, a hidden angle, tempo 0.8-1.2x).

- **clean**: the rep as recorded, against the rule labels (the rules score 100 % by definition).
- **noisy**: the same rep with phone-like noise (4 degrees on every angle in every frame, 10% of the frames lost, speeds computed again), still against the rule labels of the clean rep. The rules are run on the noisy angle.

The networks were trained with the same kind of noise, so the noisy test favours them; the 50 hand-labelled reps (below) are the honest test.

Borders: when the movement starts, when the peak is reached and when the movement ends, as the median error in milliseconds. The rule labels change phase 4.19 times per rep on average.

## Noisy test (the ladder)

| step                   | frame accuracy   | macro F1      |   start (ms, median) |   peak (ms) |   end (ms) |   changes per rep | reps with no extra changes   |
|:-----------------------|:-----------------|:--------------|---------------------:|------------:|-----------:|------------------:|:-----------------------------|
| F1-0 the rules         | 0.902 ± 0.009    | 0.900 ± 0.009 |                   33 |          33 |         33 |              7.38 | 36%                          |
| F1-1 causal TCN        | 0.818 ± 0.025    | 0.818 ± 0.025 |                   67 |          60 |         33 |              7.76 | 36%                          |
| F1-2 one-direction GRU | 0.808 ± 0.027    | 0.808 ± 0.027 |                   67 |          67 |         33 |              5.97 | 49%                          |

| step                   | noisy frame accuracy   | verdict                                               |
|:-----------------------|:-----------------------|:------------------------------------------------------|
| F1-0 the rules         | 0.902 ± 0.009          | the baseline                                          |
| F1-1 causal TCN        | 0.818 ± 0.025          | not kept vs F1-0: mean 0.818 vs 0.902, wins 0/5 folds |
| F1-2 one-direction GRU | 0.808 ± 0.027          | not kept vs F1-0: mean 0.808 vs 0.902, wins 0/5 folds |

**Chosen: F1-0 the rules.**

## Clean test

| step                   | frame accuracy   | macro F1      |   start (ms, median) |   peak (ms) |   end (ms) |   changes per rep | reps with no extra changes   |
|:-----------------------|:-----------------|:--------------|---------------------:|------------:|-----------:|------------------:|:-----------------------------|
| F1-0 the rules         | 1.000 ± 0.000    | 1.000 ± 0.000 |                    0 |           0 |          0 |              4.19 | 100%                         |
| F1-1 causal TCN        | 0.837 ± 0.025    | 0.837 ± 0.025 |                   67 |          60 |         33 |              4.24 | 84%                          |
| F1-2 one-direction GRU | 0.825 ± 0.029    | 0.825 ± 0.029 |                   67 |          67 |         33 |              3.99 | 86%                          |

The networks do not see the future, the rules do (they know where the peak of the whole rep is), so on clean reps the networks cannot match the rule labels exactly.

## Per exercise (F1-0 the rules, noisy test)

| exercise           |   reps |   accuracy |   macro F1 |   start (ms) |   peak (ms) |   end (ms) |   changes per rep |
|:-------------------|-------:|-----------:|-----------:|-------------:|------------:|-----------:|------------------:|
| squat              |   1108 |      0.858 |      0.831 |           67 |          33 |         33 |              8.5  |
| sit_to_stand       |    298 |      0.84  |      0.831 |          133 |          33 |         67 |             11.22 |
| shoulder_abduction |   1329 |      0.942 |      0.942 |           33 |          33 |         33 |              5.87 |
| shoulder_flexion   |   1235 |      0.915 |      0.914 |           33 |          33 |         33 |              7.37 |
| elbow_flexion      |    847 |      0.906 |      0.905 |           33 |          33 |          0 |              6.69 |
| knee_extension     |     90 |      0.735 |      0.602 |          100 |          33 |         33 |             13.11 |

## Training

|   fold | model   |   best_epoch |   epochs |   es_loss |
|-------:|:--------|-------------:|---------:|----------:|
|      0 | tcn     |           18 |       26 |  0.396825 |
|      0 | gru     |           31 |       39 |  0.452664 |
|      1 | tcn     |           20 |       28 |  0.422978 |
|      1 | gru     |           25 |       33 |  0.481382 |
|      2 | tcn     |           40 |       48 |  0.353868 |
|      2 | gru     |           51 |       59 |  0.392938 |
|      3 | tcn     |           18 |       26 |  0.378424 |
|      3 | gru     |           32 |       40 |  0.409234 |
|      4 | tcn     |           30 |       38 |  0.362263 |
|      4 | gru     |           43 |       51 |  0.36779  |

## What this means

- The comparison favours the rules: they read the whole finished rep (they know where its peak is), the networks see only past frames, as a live engine must. A rule that also decides without the future was not built, so this phase does not say whether a network beats a live rule.
- With noise, the networks change phase about as often as the rules (see the table), so the strong training noise did not make them steadier on these reps.
- For finished reps (the session report, tempo per phase) the rules are free and the best here. A live per-frame phase is not ready; the hand-labelled reps and the team's phone videos decide it.

## What is saved

Nothing: the rules stay the phase labeller.

## Not done here

- **The 50 hand-labelled reps** (guide 06, F1): someone of the team marks the 3 borders of 50 reps by hand; then frame accuracy and border errors are measured against those labels, for the rules and the networks. This is the honest test and needs the team's time.
- Phone videos of the team (noisy data that is really noisy): phase 10.
- A stream that is not cut into reps (the live engine): the networks were trained on cut reps.
