# Model card: model A, rep quality

**Purpose.** For every finished rep: the probability that it is incorrect. The app shows quality = 100 x (1 - probability) per rep.

**model_version:** `quality-1.0` (bundle `models-2026-11-13`; phase 2 LightGBM + phase 4 calibration).

188 inputs, in this order (the rep's 184 summaries, the number of frames, the duration, the exercise family and the camera; one-hot inside the model):

<details><summary>the list</summary>

`elbow_left__reliable_share`, `elbow_left__start`, `elbow_left__end`, `elbow_left__min`, `elbow_left__max`, `elbow_left__range`, `elbow_left__mean`, `elbow_left__std`, `elbow_left__max_change`, `elbow_left__speed_p95`, `elbow_left__t_min`, `elbow_left__t_max`, `elbow_right__reliable_share`, `elbow_right__start`, `elbow_right__end`, `elbow_right__min`, `elbow_right__max`, `elbow_right__range`, `elbow_right__mean`, `elbow_right__std`, `elbow_right__max_change`, `elbow_right__speed_p95`, `elbow_right__t_min`, `elbow_right__t_max`, `shoulder_left__reliable_share`, `shoulder_left__start`, `shoulder_left__end`, `shoulder_left__min`, `shoulder_left__max`, `shoulder_left__range`, `shoulder_left__mean`, `shoulder_left__std`, `shoulder_left__max_change`, `shoulder_left__speed_p95`, `shoulder_left__t_min`, `shoulder_left__t_max`, `shoulder_right__reliable_share`, `shoulder_right__start`, `shoulder_right__end`, `shoulder_right__min`, `shoulder_right__max`, `shoulder_right__range`, `shoulder_right__mean`, `shoulder_right__std`, `shoulder_right__max_change`, `shoulder_right__speed_p95`, `shoulder_right__t_min`, `shoulder_right__t_max`, `hip_left__reliable_share`, `hip_left__start`, `hip_left__end`, `hip_left__min`, `hip_left__max`, `hip_left__range`, `hip_left__mean`, `hip_left__std`, `hip_left__max_change`, `hip_left__speed_p95`, `hip_left__t_min`, `hip_left__t_max`, `hip_right__reliable_share`, `hip_right__start`, `hip_right__end`, `hip_right__min`, `hip_right__max`, `hip_right__range`, `hip_right__mean`, `hip_right__std`, `hip_right__max_change`, `hip_right__speed_p95`, `hip_right__t_min`, `hip_right__t_max`, `knee_left__reliable_share`, `knee_left__start`, `knee_left__end`, `knee_left__min`, `knee_left__max`, `knee_left__range`, `knee_left__mean`, `knee_left__std`, `knee_left__max_change`, `knee_left__speed_p95`, `knee_left__t_min`, `knee_left__t_max`, `knee_right__reliable_share`, `knee_right__start`, `knee_right__end`, `knee_right__min`, `knee_right__max`, `knee_right__range`, `knee_right__mean`, `knee_right__std`, `knee_right__max_change`, `knee_right__speed_p95`, `knee_right__t_min`, `knee_right__t_max`, `trunk_tilt_left__start`, `trunk_tilt_left__end`, `trunk_tilt_left__min`, `trunk_tilt_left__max`, `trunk_tilt_left__range`, `trunk_tilt_left__mean`, `trunk_tilt_left__std`, `trunk_tilt_left__max_change`, `trunk_tilt_left__speed_p95`, `trunk_tilt_left__t_min`, `trunk_tilt_left__t_max`, `trunk_tilt_right__start`, `trunk_tilt_right__end`, `trunk_tilt_right__min`, `trunk_tilt_right__max`, `trunk_tilt_right__range`, `trunk_tilt_right__mean`, `trunk_tilt_right__std`, `trunk_tilt_right__max_change`, `trunk_tilt_right__speed_p95`, `trunk_tilt_right__t_min`, `trunk_tilt_right__t_max`, `trunk_tilt_mid__start`, `trunk_tilt_mid__end`, `trunk_tilt_mid__min`, `trunk_tilt_mid__max`, `trunk_tilt_mid__range`, `trunk_tilt_mid__mean`, `trunk_tilt_mid__std`, `trunk_tilt_mid__max_change`, `trunk_tilt_mid__speed_p95`, `trunk_tilt_mid__t_min`, `trunk_tilt_mid__t_max`, `trunk_lean__start`, `trunk_lean__end`, `trunk_lean__min`, `trunk_lean__max`, `trunk_lean__range`, `trunk_lean__mean`, `trunk_lean__std`, `trunk_lean__max_change`, `trunk_lean__speed_p95`, `trunk_lean__t_min`, `trunk_lean__t_max`, `shoulder_line_tilt__start`, `shoulder_line_tilt__end`, `shoulder_line_tilt__min`, `shoulder_line_tilt__max`, `shoulder_line_tilt__range`, `shoulder_line_tilt__mean`, `shoulder_line_tilt__std`, `shoulder_line_tilt__max_change`, `shoulder_line_tilt__speed_p95`, `shoulder_line_tilt__t_min`, `shoulder_line_tilt__t_max`, `hip_line_tilt__start`, `hip_line_tilt__end`, `hip_line_tilt__min`, `hip_line_tilt__max`, `hip_line_tilt__range`, `hip_line_tilt__mean`, `hip_line_tilt__std`, `hip_line_tilt__max_change`, `hip_line_tilt__speed_p95`, `hip_line_tilt__t_min`, `hip_line_tilt__t_max`, `shoulder_width__start`, `shoulder_width__end`, `shoulder_width__min`, `shoulder_width__max`, `shoulder_width__range`, `shoulder_width__mean`, `shoulder_width__std`, `shoulder_width__max_change`, `shoulder_width__speed_p95`, `shoulder_width__t_min`, `shoulder_width__t_max`, `hip_width__start`, `hip_width__end`, `hip_width__min`, `hip_width__max`, `hip_width__range`, `hip_width__mean`, `hip_width__std`, `hip_width__max_change`, `hip_width__speed_p95`, `hip_width__t_min`, `hip_width__t_max`, `n_frames`, `duration_s`, `family`, `cam`

</details>

**Output.** p_incorrect (calibrated, sigmoid); incorrect when p >= the exercise's threshold ({"elbow_flexion": 0.4417, "knee_extension": 0.4417, "other": 0.4417, "shoulder_abduction": 0.4417, "shoulder_flexion": 0.4417, "sit_to_stand": 0.4417, "squat": 0.4417}).

**Training data.** Labelled reps of the training people, both camera views, ExeCheck mirror copies included:

| dataset   |   rows |   people |   incorrect |
|:----------|-------:|---------:|------------:|
| execheck  |   2388 |        6 |        1200 |
| irds      |   3954 |       24 |         666 |
| keraal    |    337 |       13 |         222 |
| uiprmd    |   3176 |        8 |        1576 |

**Testing.** Choices on 5 person-grouped folds; the test people once (phase 10); MobiPhysio as a rank check.

**Results (test people, 95 % person bootstrap):**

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

MobiPhysio: Spearman rho 0.09 between the mean quality per set and the physiotherapists' score (23 abduction sets).

**Known weaknesses.** Lab data (Kinect turned into 2D views, healthy volunteers acting mistakes) against patients on phones; elbow flexion (IRDS only) and knee extension (an ExeCheck stand-in, 1 test person) have little data; the datasets' idea of "incorrect" is not a physiotherapist's judgement. An aid, not a verdict.

**Licences of the data.** ExeCheck: CC BY 4.0; IntelliRehabDS: CC BY 4.0; KERAAL: CC BY-NC-SA (non-commercial; a model trained on it inherits this); UI-PRMD: PDDL.

Date: 2026-11-28. Numbers: `models/reports/phase10_final.md` (test people, used once).
