# Model card: model C1, KERAAL error types (research)

**Purpose.** Research only: which of KERAAL's three error codes an incorrect rep has. Not used by the app (KERAAL's codes are not the app's mistake codes; model C2, on the team's recordings, was cancelled).

**model_version:** `mistakes-c1-1.0` (phase 8, C1-1 logistic regression, C = 0.01, one model per exercise).

186 inputs, in this order (the rep's 184 summaries, the number of frames and the duration):

<details><summary>the list</summary>

`elbow_left__reliable_share`, `elbow_left__start`, `elbow_left__end`, `elbow_left__min`, `elbow_left__max`, `elbow_left__range`, `elbow_left__mean`, `elbow_left__std`, `elbow_left__max_change`, `elbow_left__speed_p95`, `elbow_left__t_min`, `elbow_left__t_max`, `elbow_right__reliable_share`, `elbow_right__start`, `elbow_right__end`, `elbow_right__min`, `elbow_right__max`, `elbow_right__range`, `elbow_right__mean`, `elbow_right__std`, `elbow_right__max_change`, `elbow_right__speed_p95`, `elbow_right__t_min`, `elbow_right__t_max`, `shoulder_left__reliable_share`, `shoulder_left__start`, `shoulder_left__end`, `shoulder_left__min`, `shoulder_left__max`, `shoulder_left__range`, `shoulder_left__mean`, `shoulder_left__std`, `shoulder_left__max_change`, `shoulder_left__speed_p95`, `shoulder_left__t_min`, `shoulder_left__t_max`, `shoulder_right__reliable_share`, `shoulder_right__start`, `shoulder_right__end`, `shoulder_right__min`, `shoulder_right__max`, `shoulder_right__range`, `shoulder_right__mean`, `shoulder_right__std`, `shoulder_right__max_change`, `shoulder_right__speed_p95`, `shoulder_right__t_min`, `shoulder_right__t_max`, `hip_left__reliable_share`, `hip_left__start`, `hip_left__end`, `hip_left__min`, `hip_left__max`, `hip_left__range`, `hip_left__mean`, `hip_left__std`, `hip_left__max_change`, `hip_left__speed_p95`, `hip_left__t_min`, `hip_left__t_max`, `hip_right__reliable_share`, `hip_right__start`, `hip_right__end`, `hip_right__min`, `hip_right__max`, `hip_right__range`, `hip_right__mean`, `hip_right__std`, `hip_right__max_change`, `hip_right__speed_p95`, `hip_right__t_min`, `hip_right__t_max`, `knee_left__reliable_share`, `knee_left__start`, `knee_left__end`, `knee_left__min`, `knee_left__max`, `knee_left__range`, `knee_left__mean`, `knee_left__std`, `knee_left__max_change`, `knee_left__speed_p95`, `knee_left__t_min`, `knee_left__t_max`, `knee_right__reliable_share`, `knee_right__start`, `knee_right__end`, `knee_right__min`, `knee_right__max`, `knee_right__range`, `knee_right__mean`, `knee_right__std`, `knee_right__max_change`, `knee_right__speed_p95`, `knee_right__t_min`, `knee_right__t_max`, `trunk_tilt_left__start`, `trunk_tilt_left__end`, `trunk_tilt_left__min`, `trunk_tilt_left__max`, `trunk_tilt_left__range`, `trunk_tilt_left__mean`, `trunk_tilt_left__std`, `trunk_tilt_left__max_change`, `trunk_tilt_left__speed_p95`, `trunk_tilt_left__t_min`, `trunk_tilt_left__t_max`, `trunk_tilt_right__start`, `trunk_tilt_right__end`, `trunk_tilt_right__min`, `trunk_tilt_right__max`, `trunk_tilt_right__range`, `trunk_tilt_right__mean`, `trunk_tilt_right__std`, `trunk_tilt_right__max_change`, `trunk_tilt_right__speed_p95`, `trunk_tilt_right__t_min`, `trunk_tilt_right__t_max`, `trunk_tilt_mid__start`, `trunk_tilt_mid__end`, `trunk_tilt_mid__min`, `trunk_tilt_mid__max`, `trunk_tilt_mid__range`, `trunk_tilt_mid__mean`, `trunk_tilt_mid__std`, `trunk_tilt_mid__max_change`, `trunk_tilt_mid__speed_p95`, `trunk_tilt_mid__t_min`, `trunk_tilt_mid__t_max`, `trunk_lean__start`, `trunk_lean__end`, `trunk_lean__min`, `trunk_lean__max`, `trunk_lean__range`, `trunk_lean__mean`, `trunk_lean__std`, `trunk_lean__max_change`, `trunk_lean__speed_p95`, `trunk_lean__t_min`, `trunk_lean__t_max`, `shoulder_line_tilt__start`, `shoulder_line_tilt__end`, `shoulder_line_tilt__min`, `shoulder_line_tilt__max`, `shoulder_line_tilt__range`, `shoulder_line_tilt__mean`, `shoulder_line_tilt__std`, `shoulder_line_tilt__max_change`, `shoulder_line_tilt__speed_p95`, `shoulder_line_tilt__t_min`, `shoulder_line_tilt__t_max`, `hip_line_tilt__start`, `hip_line_tilt__end`, `hip_line_tilt__min`, `hip_line_tilt__max`, `hip_line_tilt__range`, `hip_line_tilt__mean`, `hip_line_tilt__std`, `hip_line_tilt__max_change`, `hip_line_tilt__speed_p95`, `hip_line_tilt__t_min`, `hip_line_tilt__t_max`, `shoulder_width__start`, `shoulder_width__end`, `shoulder_width__min`, `shoulder_width__max`, `shoulder_width__range`, `shoulder_width__mean`, `shoulder_width__std`, `shoulder_width__max_change`, `shoulder_width__speed_p95`, `shoulder_width__t_min`, `shoulder_width__t_max`, `hip_width__start`, `hip_width__end`, `hip_width__min`, `hip_width__max`, `hip_width__range`, `hip_width__mean`, `hip_width__std`, `hip_width__max_change`, `hip_width__speed_p95`, `hip_width__t_min`, `hip_width__t_max`, `n_frames`, `duration_s`

</details>

**Output.** Probabilities of Error1, Error2, Error3.

**Training data.** KERAAL training people's incorrect reps with a verified code (206 reps, 8 people; keraal_G3_P1 has 125).

**Testing.** Leave-one-person-out (phase 8); the KERAAL test people once (mainly one person).

**Results (test people):**

| exercise       |   reps |   codes |   macro_f1 |   accuracy |   macro F1, most common training code |
|:---------------|-------:|--------:|-----------:|-----------:|--------------------------------------:|
| flank_stretch  |     52 |       3 |      0.565 |      0.596 |                                 0.204 |
| hiding_face    |     46 |       3 |      0.501 |      0.522 |                                 0.195 |
| torso_rotation |     43 |       3 |      0.641 |      0.651 |                                 0.172 |
| mean           |    141 |     nan |      0.569 |      0.59  |                                 0.191 |

**Known weaknesses.** In the groups whose codes are explained (1A/2A) each exercise has almost one code, so the model partly learns the group; in group 3 the codes are not documented. Below chance on group 3 in phase 8.

**Licences of the data.** KERAAL: CC BY-NC-SA (non-commercial; a model trained on it inherits this).

Date: 2026-11-28. Numbers: `models/reports/phase10_final.md` (test people, used once).
