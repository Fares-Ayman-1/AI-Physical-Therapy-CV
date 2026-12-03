# AI Models

This part presents the machine-learning side of AI Physical Therapy: the models that judge a patient's
movement from the camera's pose points. It covers:

- what each model answers, and which ones run in the app today;
- the data and the data pipeline;
- how every model was trained and judged (the same rules for all of them);
- the results of every model, step by step, and the **one final test** on people the models never saw;
- how the models run in the patient's browser;
- the limits we know about, and what comes next.

Every number in this part was **measured** by a command in the repository (`models/`): the command writes
a report in `models/reports/` and a line in `models/experiment_log.csv`, so every number can be made again.
Where a number is a target that was not reached, it says so.

| In this folder | What it is |
|-----------------------|------------------------------------------------------------|
| `AI_Models.pdf` / `.docx` | this document |
| `figures/` | the pictures used in this document |

The model cards of the five final models are in the appendix; the same cards are in the repository
(`models/cards/`).

## 1. Six models, one app

The app counts repetitions and checks the exercise rules (angles, holds, speed) without any trained model.
The trained models add what rules cannot see. The project plan names six of them:

| Model | Question it answers | Status (28 November 2026) |
|-------|---------------------|---------------------------|
| **A** rep quality | Was this repetition done right? | **In the app** since 13 Nov: a form score 0-100 per rep, shown to the patient and the physiotherapist |
| **B** exercise recognition | Which exercise is the patient doing? | **In the app** since 28 Nov, for the physiotherapist's report only |
| **C** mistake type | Which mistake was made? | C1 (public KERAAL data): a research result; C2 (the app's own mistake codes, on the team's own recordings): cancelled |
| **D** clinical score | What clinical score would this set get? | **In the app** since 3 Dec, for the physiotherapist only: mini squat and shoulder raises |
| **E** movement confidence | Does this rep look like a normal rep of the planned exercise? | **In the app** since 28 Nov, for the physiotherapist's report only; its alert stays off |
| **F** phases and timing | Where in the rep are we? When did the mistake happen? | Research: the rules stay better than the networks tried |

All models run **in the patient's browser** (ONNX files with onnxruntime-web). The video and the pose
never leave the device; only the numbers of each repetition reach the server.

## 2. The data

### 2.1 Datasets

Five public datasets train the models and a sixth tests them from outside. The 3D datasets are turned into
the 2D pose points a phone camera gives (a front and a side view of every repetition).

| Dataset | What it is | Licence | Used for |
|---------|-----------|---------|----------|
| UI-PRMD | 10 rehab exercises, healthy people, Kinect / Vicon | PDDL | A, B |
| IntelliRehabDS (IRDS) | 9 arm exercises, patients and healthy people, Kinect | CC BY 4.0 | A, B |
| KERAAL | 3 low-back exercises, patients and healthy people, video, error types and times | CC BY-NC-SA | A, B, C1, F2 |
| ExeCheck | 10 rehab exercises, healthy people acting mistakes, Azure Kinect | CC BY 4.0 | A, B |
| KIMORE | 5 exercises, healthy people and patients, clinical scores per set | the authors' terms | B, D, E |
| MobiPhysio | 9 arm exercises, **phone video**, physiotherapists' scores | — | external test only |

KERAAL's licence is non-commercial: models trained with it inherit that limit. This is fine for DEPI; a
commercial product would have to retrain without it.

### 2.2 From nine datasets to one training table

The data pipeline (`data_pipeline/`, 7 steps, each with its own tests) turns every dataset into the same
form:

1. **read** the files of each dataset;
2. **map** them to 13 common joints (head, shoulders, elbows, wrists, hips, knees, ankles) and common axes;
3. **clean**: 30 frames per second, centred on the hips, the torso length as the unit, spikes removed,
   smoothing;
4. **cut** the recordings into repetitions;
5. compute **features**: 24 numbers per frame (8 joint angles, their reliability, trunk tilt and lean,
   shoulder and hip lines) and **184 summary numbers per repetition** (start, end, range, speed, ...);
6. attach the **labels** (correct / incorrect, error type, clinical score) where a dataset has them;
7. **split by person**: about one person in five goes to the test set, never used for training; the others
   are spread over 5 groups ("folds") for cross-validation.

The app computes exactly the same features in the browser (ported to TypeScript and checked against
Python, section 9).

### 2.3 Labelled repetitions

| Dataset | Training people | Training reps (correct / incorrect) | Test people | Test reps (correct / incorrect) |
|---------|----------------:|-------------------------------------|------------:|---------------------------------|
| UI-PRMD | 8 | 800 / 788 | 2 | 200 / 197 |
| IRDS | 24 | 1,644 / 333 | 5 | 320 / 87 |
| KERAAL | 13 | 115 / 222 | 3 | 60 / 142 |
| ExeCheck | 6 | 594 / 600 | 1 | 100 / 100 |

Every 3D repetition appears twice (two camera views) and ExeCheck adds mirrored copies: the models train on
all of them, but every score counts each repetition once, seen from the camera view the app uses for that
exercise. KIMORE has no repetition labels; it gives 378 scored sets (model D) and its healthy experts'
squats count as normal reps for model E. MobiPhysio was never used for training.

## 3. How every model was trained and judged

The same rules hold for all models (`docs/models/00_foundations.md`):

- **Split by person.** A person is in training or in testing, never both. The same person's reps look
  alike, so a split by rows would give numbers that are far too good.
- **Choose on 5 folds, test once.** Every choice (inputs, model type, settings, thresholds) is made by
  training on 4 folds of the training people and measuring on the 5th, five times. The test people are
  used **once**, at the very end (section 8).
- **The ladder.** Each model climbs from the simplest step to the most advanced: a floor (always the same
  answer) or the app's rules, then logistic regression, random forest, LightGBM / XGBoost, deep networks
  on the frame sequence (1D-CNN, GRU), skeleton networks on the joints (ST-GCN, Transformer, with
  pre-training on unlabelled reps), and finally an ensemble. **A step is kept only if it beats the step
  kept before it**: a higher mean score, better in at least 4 of the 5 folds, and not more than 0.03 worse
  on any dataset. A more complex model that is not clearly better is not kept.
- **The right measures.** IRDS is 82 % correct and KERAAL 32 %, so accuracy alone would mislead: we report
  F1, precision, recall, PR-AUC and balanced accuracy, per dataset and per exercise, as mean ± standard
  deviation over the folds.
- **Settings tuned on the same folds** (Optuna) make the fold numbers slightly optimistic; the final test
  gives the honest number.

## 4. Model A: was the repetition done right?

**Input:** one finished repetition: its 184 summaries, its length and the planned exercise. **Output:** the
probability that the rep is incorrect, calibrated; the app shows 100 × (1 − probability) as the rep's form
score.

| Step | F1 (incorrect) | PR-AUC | Verdict |
|------|---------------|--------|---------|
| A-0b always incorrect | 0.524 ± 0.059 | 0.357 | floor |
| A-1 logistic regression | 0.654 ± 0.026 | 0.684 | kept |
| A-2a random forest | 0.713 ± 0.031 | 0.776 | kept |
| A-2b LightGBM | 0.744 ± 0.046 | 0.805 | kept |
| A-2c XGBoost | 0.738 ± 0.037 | 0.802 | not kept |
| **A-2d LightGBM + own model for shoulder flexion** | **0.761 ± 0.037** | **0.821** | **chosen** |
| A-3a 1D-CNN / A-3b GRU (frame sequences) | 0.704 / 0.699 | 0.739 / 0.717 | not kept |
| A-4a ST-GCN / A-4b Transformer (joints) | 0.738 / 0.723 | 0.807 / 0.745 | not kept |
| A-4c ST-GCN + pre-training | 0.668 | 0.688 | not kept (pre-training hurt) |
| A-5a ensemble A-2d + ST-GCN | 0.782 ± 0.036 | 0.851 | not kept (better in only 3 of 5 folds) |

The tree model stays: no deep model beat it by the rule. The chosen model is calibrated (sigmoid) and the
calibration and the decision threshold travel with it into the app.

![Model A: the summaries that matter most (SHAP values of the LightGBM model).](figures/phase2_shap.png "w=150")

## 5. Model B: which exercise is the patient doing?

**Input:** a 2-second window of movement. **Output:** one of the 6 app exercises or "other". Look-alike
exercises (for example shoulder scaption next to shoulder abduction) are left out of training and checked
separately.

| Step | Macro F1 | Accuracy | Verdict |
|------|---------|----------|---------|
| B-0a most common class | 0.097 | 0.517 | floor |
| B-1 logistic regression | 0.743 ± 0.045 | 0.771 | kept |
| B-2a random forest | 0.846 ± 0.071 | 0.903 | kept |
| B-2b LightGBM | 0.903 ± 0.032 | 0.937 | kept |
| B-2c XGBoost | 0.889 ± 0.044 | 0.928 | not kept |
| B-3a 1D-CNN / B-3b GRU | 0.889 / 0.881 | 0.932 / 0.916 | not kept |
| B-4a ST-GCN (joints) | 0.922 ± 0.042 | 0.944 | kept (4 of 5 folds) |
| B-4b Transformer | 0.921 ± 0.030 | 0.946 | not kept |
| B-4c ST-GCN + pre-training | 0.942 ± 0.028 | 0.945 | not kept (3 of 5 folds) |
| **B-5a ensemble LightGBM + ST-GCN with pre-training** | **0.930 ± 0.038** | **0.952** | **chosen** (4 of 5 folds) |

**The dataset shortcut check:** a small model can tell the dataset from the same inputs, so a model could
learn "which dataset" instead of "which movement" (elbow flexion, for example, exists only in IRDS).
Removing the most dataset-like inputs did not help (B-2e, macro F1 0.893), so they stay; the external test
on phone video (section 8) is the real check.

## 6. Model C1: which mistake was made? (research)

KERAAL is the one public dataset with **error types**: three codes per exercise, explained by doctors for
two of its groups. Model C1 learns them, judged with leave-one-person-out (only 8 training people have
error codes, and one of them has 125 of the 206 reps).

| Step | Macro F1 (mean of the 3 exercises) | Verdict |
|------|-----------------------------------|---------|
| C1-0 most common code | 0.195 | floor |
| **C1-1 logistic regression** | **0.441** | **chosen** |
| C1-2 LightGBM | 0.436 | not kept |
| C1-3 1D-CNN | 0.446 | not kept (better on 1 of 3 exercises) |

**A shortcut found:** in the groups whose codes are explained, each exercise has almost one code, so the
models partly learn *which group* a person belongs to. On the volunteers who made all three mistakes on
purpose, logistic regression is below chance (0.30); only the 1D-CNN is clearly above it (0.45). C1 is
therefore a research result. **Model C2**, which would have used this method on the team's own recordings
with the app's own mistake codes, was cancelled with those recordings (section 10), so no mistake-type model
runs in the app; the app's mistake rules name the mistakes.

## 7. Models D, E and F

### 7.1 Model D: a clinical score for a whole set

**Input:** the set's repetitions (KIMORE, 4 exercises). **Output:** KIMORE's total clinical score TS
(10-50: two parts of 0-25 each). Measured as the mean absolute error (MAE) in TS points; lower is better.

| Step | MAE | Spearman ρ | Verdict |
|------|-----|-----------|---------|
| D-0b mean of the exercise | 8.37 ± 1.04 | 0.16 | the number to beat |
| D-1 ridge regression | 7.55 ± 1.29 | 0.53 | kept |
| **D-2a LightGBM** | **6.51 ± 1.19** | **0.55** | **chosen**: 22 % below the mean (aim: 20 %) |
| D-2b LightGBM, two sub-scores added | 6.57 | 0.56 | not kept |
| D-2c LightGBM, all 741 set features | 6.15 | 0.60 | not kept (3 of 5 folds) |
| D-3 multiple-instance network | 6.74 | 0.56 | not kept |

![Model D: predicted against true clinical score, by group (5 folds).](figures/phase7_predicted_vs_true.png "w=140")

**D2, the app's session score.** The app scores a session with fixed weights (35 % range of motion, 35 %
correct reps, 15 % tempo, 15 % stability). On KIMORE's squat sets we checked how well this formula orders
sets like the clinicians did; weights fitted to the clinical score are a proposal for the physiotherapist,
who decides (section 8).

### 7.2 Model E: does this rep look normal?

Model E learns only from **normal** reps (verified correct reps and KIMORE's healthy experts) and scores
how far a new rep is from them, for the planned exercise. Measured with three tests: normal reps against
incorrect reps, against other exercises, and against **tracking failures** made on purpose (jitter, a frozen
joint, left/right swapped, a joint jumping away, the legs missing). The main number is the mean ROC-AUC
of the three tests.

| Step | Mean ROC-AUC | Verdict |
|------|-------------|---------|
| E-1b Mahalanobis + residual on the summaries (phase 5) | 0.873 | chosen in phase 5 (the app's first model E) |
| E-3a sequence autoencoder | 0.787 | not kept |
| E-3b autoencoder + E-1b | 0.888 | kept (5 of 5 folds) |
| E-4a distance in model A's learned space | 0.872 | not kept |
| **E-4b model A's learned space + E-1b** | **0.900** | **chosen** (5 of 5 folds) |

The score becomes a **confidence** from 0 to 1 (the share of normal reps that look less normal). The app's
alert rule is "at least half of a session's reps at confidence 0.2 or less"; because a person's reps look
alike, the mapping was stretched so that only 3 % of normal reps fall at 0.2 or less, which keeps false
alarms on 10-rep sessions of normal reps at 4.3 % (aim: under 5 %).

![Model E: confidence of the validation reps by kind (dashed line: the alert's 0.2).](figures/phase5_confidence.png "w=150")

### 7.3 Model F: phases and mistake timing (research)

- **F1, movement phases** (rest, going, hold, returning for every frame): labels made by rules on the
  exercise's main angle. With phone-like noise added, the rules label 90 % of frames right against 82 %
  for a causal 1D-CNN and 81 % for a GRU, so the rules stay. The comparison favours the rules (they see
  the whole rep; a live network sees only the past); the honest test needs 50 reps labelled by hand.
- **F2, mistake timing** (KERAAL's marked error times, 64 incorrect reps of 6 people): a network overlaps
  the true mistake by 0.09 on average, less than simply taking the exercise's average mistake time (0.15).
  Too little data, and with the team's own recordings cancelled there is no timing model for the app.

## 8. The final test

The test people were predicted **once**, after every choice had been made, with the models exactly as
saved (`python -m models.final.test`). No model was changed after these numbers were seen. Intervals are
95 % intervals from 1000 resamplings of the test people (a group with one person has none).

| Model | Test people | Training people (5 folds, pooled) | Target |
|-------|-------------|---------------------------|--------|
| A: F1 of incorrect reps, all | 0.758 [0.637, 0.819] | 0.767 | 0.85 per app exercise: **not met** (met only for knee extension: 10 reps, 1 person) |
| B: macro F1 / accuracy | 0.938 [0.845, 0.987] / 0.949 | 0.925 / 0.951 | 0.90: **met** |
| C1: macro F1 (mainly one person) | 0.57 (most common code: 0.19) | 0.44 (leave one person out) | research |
| D: MAE / Spearman ρ (53 sets) | 6.37 [5.17, 7.69] / 0.65 | 6.51 / 0.55 | 20 % below the mean: **met** (22 %) |
| E: mean ROC-AUC of the 3 tests | 0.914 | 0.900 | report |

**Model A per app exercise (test people):**

| Exercise | Reps | People | F1 (incorrect) [95 %] |
|----------|-----:|-------:|------------------------|
| Squat | 50 | 3 | 0.837 |
| Sit-to-stand | 40 | 2 | 0.816 |
| Shoulder abduction | 133 | 8 | 0.783 [0.514, 0.951] |
| Forward arm raise (shoulder flexion) | 100 | 5 | 0.783 |
| Elbow flexion | 80 | 4 | 0.696 |
| Knee extension | 10 | 1 | 1.000 (one person) |

**External test on phone video (MobiPhysio, never trained on).** This is where the lab data and real phones
part ways:

| Check | Result |
|-------|--------|
| B: MobiPhysio shoulder abductions recognised | **65.7 %** (aim: 85 %); the app's first model B: 55.0 % |
| A: mean form score per set against the physiotherapists' score (23 sets) | Spearman ρ 0.09 |
| D: predicted score against the physiotherapists' score (23 sets) | Spearman ρ −0.35 (another exercise and scale: a weak check) |
| E: MobiPhysio abduction sessions on which the alert would fire | **44 %** |

**Leave one dataset out (model A, training people):** trained without a dataset, model A tells correct
from incorrect squats of that dataset barely better than chance (ROC-AUC 0.44-0.46): it depends on the
dataset more than on the movement.

**D2 on the test squat sets (13 sets):** the app's session-score formula orders the sets like the clinicians
with Spearman ρ −0.07; the weights fitted on the training sets (range of motion 0.47, stability 0.53) reach
0.73. The fitted weights go to the physiotherapist; the app's weights change only with their agreement.

## 9. Into the app

| Step | What was done |
|------|---------------|
| Export | Every chosen model became an ONNX file: tree models as ONNX tree ensembles, networks with PyTorch's export, the confidence mapping inside the graph |
| Check | Every file gives the Python model's answers: trees to float rounding, networks within 4 × 10⁻⁷ on the CPU; no decision changed |
| Same features | The cleaning and the features were ported to TypeScript; a test recomputes them from raw pose frames and compares with Python (within 10⁻⁴) |
| Speed (browser runtime, one thread) | model A 0.13 ms per rep, model E 1.4 ms, model B 36 ms (its skeleton network), once per finished rep |
| Size | 15 MB of model files (about 10 MB compressed), downloaded once while the patient gets into position |
| Database | three new columns per repetition (`ai_exercise`, `ai_exercise_p`, `confidence`, migration 0007); see the addendum of Part 3 |

**Who sees what.** Because of the phone results above, the team decided that models B and E are shown
**only to the physiotherapist**, as columns of the session report ("Exercise (AI)", "Movement (AI)"), marked
as a trial. The patient sees no warning, and the abnormal-movement alert stays off. Model A's form score is
shown to both, and whether a rep counts as correct still comes from the exercise rules.

**Model D** joined on 3 December 2026: at the end of a mini squat or shoulder-raise session the browser works out
KIMORE's set numbers over the reps in groups of 5 and shows the physiotherapist a clinical score out of 50, as a trial
(a session column `clinical_score`, migration 0008). On squats it was no better than KIMORE's average in the final
test, and the report says so next to the number. Its export uses ONNX's older tree operator, because onnxruntime 1.22
summed this model's trees wrongly with the newer one.

**AI session summaries** joined on 3 December 2026. They use a language model, not one of our trained models:
after the session is saved, the server sends Claude (Anthropic's `claude-haiku-5-5`) the session's numbers and the
exercise's own mistake texts, never a name, an id or a date, and gets back a short summary in English and Arabic.
Every answer is checked before it is used: each number in the text must come from the session, each text must be in
its own language, and its length must be sensible. If the model is off, slow, refuses or fails a check, the fixed
template writes the summary, as before. The text is labelled "Written by AI" for the patient and the
physiotherapist, and a script runs the prompt on 32 fixed sessions after every change. It is off until the API
key is set on the server.

## 10. Limits and next steps

**Limits we know about:**

- The training data is lab data (Kinect turned into 2D views, healthy volunteers acting mistakes); on phone
  video the models are clearly weaker (section 8).
- Some exercises have little data: elbow flexion comes from one dataset, knee extension is a stand-in
  (standing leg extension, one test person).
- A dataset's idea of "incorrect" is not a physiotherapist's judgement. The form score is an aid, never a
  verdict.
- KERAAL's test people are mainly one person; ExeCheck has one test person.

**Cancelled (3 December 2026): the team's own phone videos.** They were planned as the real phone test of
A, B and E, the data for model C2 (the app's own mistake codes) and the data to recalibrate E's alert on phone
video. The project ends without them, so MobiPhysio (section 8) is the only phone-video evidence. That is why
models B, D and E stay a trial shown only to the physiotherapist and E's alert stays off.

**Next:**

1. 50 repetitions labelled by hand for model F1.
2. The D2 weights to the physiotherapist.

## Appendix: model cards

### Model A, rep quality

**Purpose.** For every finished rep: the probability that it is incorrect. The app shows quality = 100 x (1 - probability) per rep.

**model_version:** `quality-1.0` (bundle `models-2026-11-13`; phase 2 LightGBM + phase 4 calibration).

188 inputs, in this order (the rep's 184 summaries, the number of frames, the duration, the exercise family and the camera; one-hot inside the model):

(the full list: `models/cards/model_a_quality.md`)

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

Date: 2026-11-28. Numbers: section 8 (test people, used once).

### Model B, exercise recognition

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

Date: 2026-11-28. Numbers: section 8 (test people, used once).

### Model C1, KERAAL error types (research)

**Purpose.** Research only: which of KERAAL's three error codes an incorrect rep has. Not used by the app (KERAAL's codes are not the app's mistake codes; model C2, on the team's recordings, was cancelled).

**model_version:** `mistakes-c1-1.0` (phase 8, C1-1 logistic regression, C = 0.01, one model per exercise).

186 inputs, in this order (the rep's 184 summaries, the number of frames and the duration):

(the full list: `models/cards/model_c1_keraal_errors.md`)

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

Date: 2026-11-28. Numbers: section 8 (test people, used once).

### Model D, clinical score (KIMORE TS)

**Purpose.** A clinical score (KIMORE's TS, 10-50) for a set of one exercise. In the app since 3 Dec 2026 for the mini squat and the shoulder raises, shown to the physiotherapist only as a trial.

**model_version:** `clinical-d1-1.0` (phase 7, D-2a LightGBM).

54 inputs, in this order (set aggregates of the reps' summaries (mean, spread), the number of reps, the duration, the moving joint's range, and the KIMORE exercise):

(the full list: `models/cards/model_d_clinical.md`)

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

Date: 2026-11-28. Numbers: section 8 (test people, used once).

### Model E, movement confidence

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

Date: 2026-11-28. Numbers: section 8 (test people, used once).

