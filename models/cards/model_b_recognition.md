# Model card: model B, exercise recognition

**Purpose.** Which exercise is being done (the 6 app exercises or other), from a 2-second window, to warn when the patient does another exercise than the planned one.

**model_version:** chosen `recognition-phase6` (B-5a: phase 3 LightGBM + phase 6 ST-GCN with pre-training, probabilities averaged, temperature 0.733); NOT exported yet: the app runs `recognition-1.0` (phase 3 LightGBM, bundle models-2026-11-13).

**Inputs.** The LightGBM part: the 184 summaries of the centred 60-frame window (30 fps). The ST-GCN part: the same window of the 13 joints (x, y, their speeds and a "not seen" mask: 65 channels, torso units).

**Output.** Probabilities of squat, sit_to_stand, shoulder_abduction, shoulder_flexion, elbow_flexion, knee_extension, other (in this order).

**Training data.** Every usable rep of the training people except the look-alike exercises (scaption, forward elevation), both views:

| dataset   |   rows |   people |
|:----------|-------:|---------:|
| execheck  |   2148 |        6 |
| irds      |   3540 |       24 |
| keraal    |    408 |       13 |
| kimore    |   1712 |       63 |
| uiprmd    |   2856 |        8 |

**Testing.** 5 person-grouped folds; the test people once; MobiPhysio (phone video, never trained on).

**Results (test people, look-alikes left out):**

| model                            |   reps | macro F1 [95 %]      | accuracy [95 %]      |   balanced accuracy |
|:---------------------------------|-------:|:---------------------|:---------------------|--------------------:|
| B-5a ensemble (chosen, phase 6)  |   1227 | 0.938 [0.845, 0.987] | 0.949 [0.884, 0.994] |               0.934 |
| B-2b LightGBM (the app's model)  |   1227 | 0.912 [0.803, 0.970] | 0.936 [0.861, 0.980] |               0.909 |
| B-4c ST-GCN + pre-training alone |   1227 | 0.905 [0.770, 0.985] | 0.909 [0.797, 0.988] |               0.89  |

| class              |   reps |   F1 (chosen) |   F1 (app) |
|:-------------------|-------:|--------------:|-----------:|
| squat              |    119 |         0.967 |      0.951 |
| sit_to_stand       |     40 |         1     |      0.963 |
| shoulder_abduction |    133 |         0.863 |      0.842 |
| shoulder_flexion   |    101 |         0.856 |      0.766 |
| elbow_flexion      |     80 |         0.902 |      0.886 |
| knee_extension     |     10 |         1     |      1     |
| other              |    744 |         0.976 |      0.975 |

MobiPhysio:

| model   |   abduction reps | recognised as shoulder abduction   |   other exercises' reps | recognised as other   | abduction reps called                                |
|:--------|-----------------:|:-----------------------------------|------------------------:|:----------------------|:-----------------------------------------------------|
| chosen  |              251 | 65.7%                              |                      74 | 74.3%                 | shoulder_abduction 165, other 84, shoulder_flexion 2 |
| app     |              251 | 55.0%                              |                      74 | 77.0%                 | shoulder_abduction 138, other 113                    |

**Known weaknesses.** Some exercises come from one dataset only, so the model can learn the dataset; knee extension is a stand-in (standing leg extension); front-view squats and side-view abductions are harder. Trust the phone-video checks more than the lab test.

**Licences of the data.** ExeCheck: CC BY 4.0; IntelliRehabDS: CC BY 4.0; KERAAL: CC BY-NC-SA (non-commercial; a model trained on it inherits this); KIMORE: the authors' terms (not checked for commercial use); UI-PRMD: PDDL.

Date: 2026-11-28. Numbers: `models/reports/phase10_final.md` (test people, used once).
