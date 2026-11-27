# Model card: model E, movement confidence

**Purpose.** For every finished rep: how much it looks like a normal, good rep of the planned exercise (0-1), for the abnormal-movement alert (at least half of a session's reps at 0.2 or less).

**model_version:** chosen `confidence-phase9` (E-4b model A's space + E-1b, 20 components: model A's 1D-CNN embedding + phase 5's detector, each divided by its median, added); NOT exported yet: the app runs `confidence-1.0` (phase 5, Mahalanobis + residual on the summaries, bundle models-2026-11-13).

**Inputs.** The rep's 184 summaries + duration (the detector), and the rep's 32 frame channels resampled to 64 frames (model A's 1D-CNN), with the planned exercise.

**Output.** Confidence 0-1 (share of held-out normal reps that look less normal, stretched so that 3% of normal reps are at 0.2 or less).

**Training data.** Normal reps only: verified correct reps of the training people + KIMORE's healthy-expert squats; model A's 1D-CNN on the training people's labelled reps.

**Testing.** 5 person-grouped folds; the test people once.

**Results (test people), ROC-AUC per exercise:**

| exercise           |   normal reps |   incorrect (chosen) |   other (chosen) |   failure (chosen) |   mean (chosen) |   incorrect (app) |   other (app) |   failure (app) |   mean (app) |
|:-------------------|--------------:|---------------------:|-----------------:|-------------------:|----------------:|------------------:|--------------:|----------------:|-------------:|
| squat              |            39 |                0.646 |            0.999 |              0.812 |           0.819 |             0.65  |         1     |           0.771 |        0.807 |
| sit_to_stand       |            20 |                0.995 |            1     |              0.917 |           0.971 |             0.985 |         1     |           0.907 |        0.964 |
| shoulder_abduction |            90 |                0.711 |            0.991 |              0.891 |           0.864 |             0.649 |         0.989 |           0.872 |        0.837 |
| shoulder_flexion   |            57 |                0.799 |            0.944 |              0.945 |           0.896 |             0.863 |         0.968 |           0.883 |        0.905 |
| elbow_flexion      |            65 |                0.917 |            0.991 |              0.927 |           0.945 |             0.847 |         0.988 |           0.824 |        0.886 |
| knee_extension     |             5 |                1     |            1     |              0.96  |           0.987 |             1     |         1     |           0.88  |        0.96  |

Sessions: false alarms 7.1% of 28 (app 3.6% of 28); another exercise 88.1% of 733; tracking failures 74.3% of 140; MobiPhysio abduction 44.0% of 25.

**Known weaknesses.** "Normal" is learnt from mostly healthy lab people; patients and phones look less normal. Knee extension and sit-to-stand have few normal reps. A prompt for the therapist to look, never a diagnosis.

**Licences of the data.** ExeCheck: CC BY 4.0; IntelliRehabDS: CC BY 4.0; KERAAL: CC BY-NC-SA (non-commercial; a model trained on it inherits this); UI-PRMD: PDDL.

Date: 2026-11-28. Numbers: `models/reports/phase10_final.md` (test people, used once).
