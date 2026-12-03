# Model card: model D, clinical score (KIMORE TS)

**Purpose.** A clinical score (KIMORE's TS, 10-50) for a set of one exercise. In the app since 3 Dec 2026 for the mini squat and the shoulder raises, shown to the physiotherapist only as a trial.

**model_version:** `clinical-d1-1.0` (phase 7, D-2a LightGBM).

54 inputs, in this order (set aggregates of the reps' summaries (mean, spread), the number of reps, the duration, the moving joint's range, and the KIMORE exercise):

<details><summary>the list</summary>

`shoulder_left__range__mean`, `shoulder_left__speed_p95__mean`, `shoulder_left__std__mean`, `shoulder_right__range__mean`, `shoulder_right__speed_p95__mean`, `shoulder_right__std__mean`, `elbow_left__range__mean`, `elbow_left__speed_p95__mean`, `elbow_left__std__mean`, `elbow_right__range__mean`, `elbow_right__speed_p95__mean`, `elbow_right__std__mean`, `hip_left__range__mean`, `hip_left__speed_p95__mean`, `hip_left__std__mean`, `hip_right__range__mean`, `hip_right__speed_p95__mean`, `hip_right__std__mean`, `knee_left__range__mean`, `knee_left__speed_p95__mean`, `knee_left__std__mean`, `knee_right__range__mean`, `knee_right__speed_p95__mean`, `knee_right__std__mean`, `trunk_tilt_mid__range__mean`, `trunk_tilt_mid__speed_p95__mean`, `trunk_tilt_mid__std__mean`, `trunk_lean__range__mean`, `trunk_lean__speed_p95__mean`, `trunk_lean__std__mean`, `shoulder_line_tilt__range__mean`, `shoulder_line_tilt__speed_p95__mean`, `shoulder_line_tilt__std__mean`, `shoulder_width__range__mean`, `shoulder_width__speed_p95__mean`, `shoulder_width__std__mean`, `shoulder_left__range__std`, `shoulder_right__range__std`, `elbow_left__range__std`, `elbow_right__range__std`, `hip_left__range__std`, `hip_right__range__std`, `knee_left__range__std`, `knee_right__range__std`, `trunk_tilt_mid__range__std`, `trunk_lean__range__std`, `shoulder_line_tilt__range__std`, `shoulder_width__range__std`, `n_reps`, `duration_mean`, `duration_cv`, `moving_range_mean`, `moving_range_cv`, `exercise`

</details>

**Output.** TS on KIMORE's scale: 10 to 50 (PO + CF, 0-25 each), not 0-100.

**Training data.** 248 scored KIMORE training sets (63 people, 4 exercises).

**Testing.** 5 person-grouped folds; the 53 test sets (14 people) once; MobiPhysio rank check.

**Results (test sets):**

| exercise                  |   sets |   people | MAE [95 %]         |   MAE of D-0b (mean per exercise) | Spearman rho [95 %]   |
|:--------------------------|-------:|---------:|:-------------------|----------------------------------:|:----------------------|
| all                       |     53 |       14 | 6.37 [5.17, 7.69]  |                              8.19 | 0.650 [0.486, 0.759]  |
| lateral_tilt_of_the_trunk |     13 |       13 | 7.15 [4.84, 9.67]  |                             11.42 | 0.790 [0.445, 0.966]  |
| lifting_of_the_arms       |     13 |       13 | 4.56 [2.51, 6.51]  |                              6.07 | 0.501 [-0.086, 0.904] |
| squatting                 |     13 |       13 | 8.81 [6.81, 10.96] |                              8.18 | 0.127 [-0.547, 0.655] |
| trunk_rotation            |     14 |       14 | 5.08 [3.05, 7.07]  |                              7.16 | 0.727 [0.304, 0.932]  |

Healthy vs patients (ROC-AUC of the predicted TS): 0.76; inside the healthy groups rho 0.35, inside the patients rho 0.63. MobiPhysio abduction sets: rho -0.35.

**Known weaknesses.** Predictions are pulled towards the middle (low scores of patients come out too high); one dataset, Kinect; the drivers (SHAP) are elbow features more than the clinical ones.

**Licences of the data.** KIMORE: the authors' terms (not checked for commercial use).

Date: 2026-11-28. Numbers: `models/reports/phase10_final.md` (test people, used once).
