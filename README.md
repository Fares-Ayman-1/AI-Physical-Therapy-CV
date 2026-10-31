# AI Physical Therapy

**An AI rehabilitation assistant that turns any phone or laptop camera into a home exercise coach.**
It watches the patient, counts every repetition, corrects the form out loud in Arabic or English, and
reports the results to the physiotherapist.

Graduation project of the Digital Egypt Pioneers Initiative (DEPI), Microsoft Machine Learning track, 2026.

---

## The problem, and our answer

After an injury or an operation, a physiotherapist gives the patient exercises to do at home. Between two
clinic visits **nobody is watching**:

- patients skip sessions or stop early;
- they do the movement wrong: too fast, not far enough, or "cheating" with another joint;
- joint movement is only measured at the clinic.

Our answer: the camera the patient already owns becomes a coach that does four things.

|                    |                                                             |
| ------------------ | ----------------------------------------------------------- |
| **Watches**  | finds the body's joints through the camera (MediaPipe Pose) |
| **Counts**   | counts every repetition                                     |
| **Corrects** | speaks up when the form slips, on screen and out loud       |
| **Reports**  | sends the numbers (never the video) to the physiotherapist  |

It is an **assistant, not a replacement**: the physiotherapist makes every clinical decision.

---

## Where we are (October 2026)

| Part                                                                                               | Status                                              |
| -------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Project proposal + technical guide (English 42 pages, Arabic 48 pages)                             | ✅ done                                             |
| Data: 9 datasets chosen and licences checked; the core ones downloaded (about 35 GB, not in git)   | ✅ done                                             |
| Prototype: live coach for 3 exercises (skeleton, angle, rep counter, mistake rules, voice, report) | ✅ works; **not yet tested on a real person** |
| Data pipeline: raw datasets → one clean, labelled training set, split by person                   | ✅ all 7 phases done                                |
| Machine-learning models                                                                            | ⏭️ next                                           |
| Web app, server, patient and therapist dashboards                                                  | 🗓️ planned                                        |

The accuracy numbers in the proposal are **targets**, not results. No model has been trained yet.

---

## How a session works

```
camera → MediaPipe Pose → smoothing (One-Euro) → joint angle → rep counter (two thresholds)
       → mistake rules (live + end of rep) → feedback on screen (+ voice) → session report (JSON)
```

In the full design:

1. the therapist sets the plan (exercise, sets, reps, target angle);
2. the app checks that the needed joints are visible;
3. the patient exercises while the app draws the skeleton, counts reps and corrects live;
4. the patient logs pain (0–10);
5. only the numbers are sent to the therapist's dashboard.

Today the prototype does steps 2 and 3 and saves the report on the computer.

---

## What is in this repository

```
AI_Physical_Therapy_Proposal.pdf             the project proposal (DEPI)
AI_Physical_Therapy_Technical_Guide.pdf      the whole plan explained simply (English, 42 pages)
AI_Physical_Therapy_Technical_Guide_AR.pdf   the same in Arabic (48 pages)
pipline.jpeg                                 the 20-step plan (see Roadmap)
prototype/        the live exercise coach: rules only, no machine learning yet
data/             one folder per dataset: a README and download links (the data itself is not in git)
data_pipeline/    turns the raw datasets into one training set, in 7 phases
docs/             every line of code explained, in English and Arabic
presentation/     the sources of our 17-slide presentation
```

Each folder has its own README with the details:

- [prototype/README.md](prototype/README.md)
- [data_pipeline/README.md](data_pipeline/README.md)
- [docs/code_explained/README.md](docs/code_explained/README.md)
- [presentation/README.md](presentation/README.md)
- one per dataset, e.g. [data/01_UI-PRMD/README.md](data/01_UI-PRMD/README.md)

The datasets and everything the pipeline produces (`data/interim/`) are kept out of git, because of their
size and their licences.

---

## Quick start

Tested on Windows 11 with Python 3.13, numpy 2.2, pandas 2.3, scipy 1.16, matplotlib 3.10, MediaPipe 1.0.1
and OpenCV 5.0.

**Install:**

```bash
pip install -r prototype/requirements.txt
pip install pandas scipy matplotlib
```

The first line is for the prototype; the second adds what the data pipeline needs.

**Try the coach** (needs a webcam; run inside `prototype/`):

```bash
cd prototype
python download_model.py full
python run_demo.py
python run_demo.py --exercise shoulder_abduction --side right --voice
```

**Get the data** (about 5 GB for the core files; see [data/data_links.txt](data/data_links.txt)):

```bash
python data/download_data.py --list
python data/download_data.py all
```

**Build the training set** (from the project folder, one phase after the other):

```bash
python -m data_pipeline.read
python -m data_pipeline.map
python -m data_pipeline.clean
python -m data_pipeline.cut_reps
python -m data_pipeline.labels
python -m data_pipeline.features
python -m data_pipeline.split
```

---

## The prototype (Level 1)

A working version of the core loop, with rules and maths only, so it works from day one. The machine-learning
models will plug in later at the "mistake rules" step.

| Exercise               | Camera | Measured angle                  | Mistakes checked                                                |
| ---------------------- | ------ | ------------------------------- | --------------------------------------------------------------- |
| `squat`              | side   | knee (hip–knee–ankle)         | not deep enough, chest drops forward, too fast                  |
| `shoulder_abduction` | front  | shoulder (hip–shoulder–elbow) | arm not high enough, leaning sideways, shoulder shrug, too fast |
| `elbow_flexion`      | side   | elbow (shoulder–elbow–wrist)  | not bent enough, upper arm moves, body swing, too fast          |

- **Knowledge base:** every exercise is one JSON file in `prototype/exercises/`, holding its angles,
  thresholds, mistakes, weights and messages in English and Arabic. A new exercise needs no Python changes.
- **Feedback:** one message at a time, by priority, with a cool-down; voice on Windows.
- **Report:** per-rep results and a weighted session score, saved as JSON in `prototype/reports/`.
- **Keys:** `q` quit · `r` reset · `v` voice on/off · `space` pause.

Details: [prototype/README.md](prototype/README.md).

---

## The data: 9 datasets

| #  | Dataset                                           | What it is                                                                                                                                 | Role              | What we use                | Licence                      |
| -- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ----------------- | -------------------------- | ---------------------------- |
| 01 | [UI-PRMD](data/01_UI-PRMD/README.md)               | 10 healthy people, 10 rehab movements, each done correctly and incorrectly; Vicon + Kinect skeletons                                       | training          | 1.26 GB                    | PDDL 1.0 (public domain)     |
| 02 | [IntelliRehabDS](data/02_IntelliRehabDS/README.md) | 29 people (15 patients, some in a wheelchair), 9 upper-body exercises, every rep marked correct / incorrect; Kinect v2                     | training          | 199 MB of skeletons        | CC BY 4.0                    |
| 03 | [KERAAL](data/03_KERAAL/README.md)                 | low-back-pain patients and healthy volunteers, 3 exercises; **what** is wrong, **where** and **when**; video + skeletons | training          | 10.5 GB (groups 1A, 2A, 3) | CC BY-NC-SA (non-commercial) |
| 04 | [ExeCheck](data/04_ExeCheck/README.md)             | 7 healthy people, 10 exercises, each done correctly and with typical mistakes; Azure Kinect                                                | training          | 139 MB (processed)         | CC BY 4.0 (per the paper)    |
| 05 | [KIMORE](data/05_KIMORE/README.md)                 | 78 people (34 patients: stroke, Parkinson's, back pain), 5 exercises, **clinical scores**; Kinect v2                                 | training          | 0.47 GB                    | research use, cite the paper |
| 06 | [MobiPhysio](data/06_MobiPhysio/README.md)         | 58 people filmed with a **smartphone**, 9 range-of-motion exercises, physiotherapist scores 0–100                                   | **testing** | 53 videos (0.99 GB)        | CC0 1.0                      |
| 07 | [QEVD-FIT-COACH](data/07_QEVD-FIT-COACH/README.md) | home workout videos; the official version has timed coach comments                                                                         | research          | Kaggle copy, 100 videos    | research only (Qualcomm)     |
| 08 | [QEVD-FIT-300K](data/08_QEVD-FIT-300K/README.md)   | 289k short fitness clips with variations and mistakes                                                                                      | research          | not downloaded             | research only (Qualcomm)     |
| 09 | [FitAQA](data/09_FitAQA/README.md)                 | a list of 38 form errors in 6 quality groups, made with experts                                                                            | research          | 1.4 MB                     | Apache 2.0                   |

- **MobiPhysio is our external test set.** It is never used for training, because it is the closest to how
  the app will really be used: a 2D phone camera and a physiotherapist's opinion.
- **Licence limits:** KERAAL and QEVD allow research use only. That is fine for a graduation project; a
  commercial product would have to retrain on open data.
- **MyoMechanix** (a paper) is used for ideas only: a knowledge graph of mistakes and weighted scoring.

---

## The data pipeline: 7 phases

The datasets come from different sensors (Vicon, Kinect, Azure Kinect, phone videos), with different
skeletons, axes, frame rates and label styles. The pipeline turns them into **one training set that looks
like what the app sees**: a 2D camera view at 30 frames per second, smoothed with the app's own filter, and
measured with the app's own angle formulas.

| Phase                 | What it does                                                                                                                                                              | Key result                                                                                            |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| **1. READ**     | one reader per dataset → the same `Recording` object                                                                                                                   | UI-PRMD 2,200 recordings, IntelliRehabDS 2,589, KERAAL 841, ExeCheck 1,400, KIMORE 385, MobiPhysio 53 |
| **2. MAP**      | every skeleton → our 13 common joints (MediaPipe order) and one set of axes                                                                                              | mirror, side and proportion checks found 3 real data problems, all fixed (see below)                  |
| **3. CLEAN**    | 30 fps, fill short gaps, remove spikes, left/right swaps and impossible bodies, centre + scale, 3D → 2D camera views; bad recordings are flagged, never silently deleted | usable: UI-PRMD 99 %, IntelliRehabDS 95 %, KERAAL 73 %, ExeCheck 100 %, KIMORE 99 %, MobiPhysio 98 %  |
| **4. CUT REPS** | whole sets → single repetitions; checked against known answers                                                                                                           | KIMORE 385 sets → 1,990 reps; MobiPhysio 53 videos → 333 reps                                       |
| **5. LABELS**   | one label table: what each label belongs to, where it comes from, how sure it is                                                                                          | labelled reps for training: UI-PRMD 1,985, IntelliRehabDS 2,384, KERAAL 539, ExeCheck 1,394           |
| **6. FEATURES** | 24 per-frame features (the app's joint angles, trunk tilt, their reliability) + summaries per sample                                                                      | the angle and tilt formulas are tested equal to the app's                                             |
| **7. SPLIT**    | train / test **by person**, 5 person-grouped folds, leakage checks, train-only scaler                                                                               | all leakage checks pass                                                                               |

**What the checks found in the raw data** (all fixed in the readers):

- **UI-PRMD:**
  - The authors' code uses a rotation order that breaks the legs (the feet move 42 cm in a squat). We
    tested all 36 options; the order we use keeps the feet still.
  - Two people (s07, s10) use the left side in five exercises (found by the phase 2 side test).
- **IntelliRehabDS:** the exercises are named after the wrong side; gesture 0 is really the right elbow
  (phase 2 side test).
- **KERAAL:** the authors' BlazePose files are misaligned with the videos, so we run our own MediaPipe on
  the videos (phase 2).
- **KIMORE:** 9 folders hold several takes (false starts, retakes), and the first one was being read. Now
  the last one is used (found in phase 4).

**How the repetition cutter was checked:**

| Answer key                                           | Result                                                                                                  |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| UI-PRMD: the authors' own cuts (200 sets × 10 reps) | exact count 93.5 %; 99.0 % of the true reps found                                                       |
| KIMORE: hand-made annotations (Abedi et al. 2023)    | exact count: arm lifting 89 %, squat 85 %, trunk rotation 76 %, lateral tilt 72 %, pelvis rotation 31 % |

Pelvis-rotation cuts are therefore marked **uncertain** and never used as single repetitions.

**Label rules:**

- **Nothing is guessed.** An unknown, undocumented or conflicting label stays empty, and its status says
  why.
- **A set's score stays a set score.** KIMORE and MobiPhysio scores are never copied onto single
  repetitions.
- **The raw labels are never changed.** This is checked on every run.
- **Disagreements are kept.** Where KERAAL's two annotators disagree, both answers are kept.

**Split by person** (a model is always tested on people it has never seen):

| Dataset        | People train / test | Samples train / test |
| -------------- | ------------------- | -------------------- |
| UI-PRMD        | 8 / 2               | 1,600 / 400          |
| IntelliRehabDS | 25 / 5              | 2,122 / 467          |
| KERAAL         | 13 / 3              | 526 / 223            |
| ExeCheck       | 6 / 1               | 1,200 / 200          |
| KIMORE         | 63 / 15             | 1,616 / 374          |
| MobiPhysio     | 0 / 45              | 0 / 333 (test only)  |

Every phase, its outputs and its known limits: [data_pipeline/README.md](data_pipeline/README.md).

---

## Results so far

| Measured                                            | Not measured yet                                                                |
| --------------------------------------------------- | ------------------------------------------------------------------------------- |
| Data quality per dataset (phase 3)                  | Angle error against a goniometer                                                |
| Repetition cutter against two answer keys (phase 4) | Rep counting on real people                                                     |
| Leakage checks of the split (phase 7)               | Exercise recognition, right/wrong reps and mistake types (no model trained yet) |
| 76 automated tests pass                             | Speed and ease of use with volunteers                                           |

**Our targets** (from the proposal, measured on people the models never saw):

| Measure                                                                    | Target                                           |
| -------------------------------------------------------------------------- | ------------------------------------------------ |
| Joint angle error, against a goniometer (the therapist's joint protractor) | ≤ 10°                                          |
| Repetitions counted correctly                                              | ≥ 95 %                                          |
| Exercise recognised correctly                                              | ≥ 90 %                                          |
| Right / wrong repetition (F1 score)                                        | ≥ 85 %                                          |
| Each mistake type (F1 score)                                               | ≥ 80 %                                          |
| Speed                                                                      | ≥ 20 frames per second, feedback in under 0.3 s |
| Ease of use (SUS survey)                                                   | ≥ 70 / 100                                      |

---

## Roadmap

Our 20-step plan ([pipline.jpeg](pipline.jpeg)) and where each step stands:

| #  | Step                                         | Status                                                    |
| -- | -------------------------------------------- | --------------------------------------------------------- |
| 1  | Data collection                              | ✅ 9 datasets, download script                            |
| 2  | Dataset unification                          | ✅ pipeline phases 1, 2 and 5                             |
| 3  | Video preprocessing                          | 🟡 dataset videos → poses at 30 fps (phases 1 and 3)     |
| 4  | Pose estimation                              | ✅ MediaPipe, in the prototype and for the video datasets |
| 5  | Pose cleaning                                | ✅ phase 3                                                |
| 6  | Skeleton normalisation                       | ✅ phase 3                                                |
| 7  | Exercise recognition                         | ⬜ not started (the user picks the exercise)              |
| 8  | Rep segmentation                             | ✅ live counter in the prototype, cutter in phase 4       |
| 9  | Phase detection                              | ⬜ not started                                            |
| 10 | Feature extraction                           | ✅ phase 6                                                |
| 11 | Form assessment (right / wrong)              | ⏭️ next: model training; rules in the prototype today   |
| 12 | Mistake classification                       | ⏭️ next: model training; rules in the prototype today   |
| 13 | When the mistake happens                     | ⬜ not started (KERAAL's error times are kept for it)     |
| 14 | Severity                                     | ⬜ not started                                            |
| 15 | Form score                                   | 🟡 rule-based score in the prototype                      |
| 16 | Feedback knowledge base                      | 🟡 the prototype's exercise JSON files (English + Arabic) |
| 17 | Feedback in natural language (LLM summaries) | ⬜ not started                                            |
| 18 | Real-time use                                | 🟡 the prototype runs live on a webcam                    |
| 19 | Backend (server, database)                   | ⬜ not started                                            |
| 20 | Deployment                                   | ⬜ not started                                            |

**Next steps:**

1. **Test on real people:** the team first, then volunteers.
2. **Train the models:** recognise the exercise, judge each repetition, name the mistake. Simple baselines
   come first, chosen with the person-grouped folds. The test people are used once, at the end, plus
   MobiPhysio as the external test.
3. **Grow to 5 exercises in the browser:** add a forward arm raise and sit-to-stand.
4. **Build the portals:** patient and therapist dashboards, plans, pain log, alerts, and summaries in
   Arabic and English.
5. **Measure everything:** a goniometer study, test videos, speed tests and a volunteer survey.
6. **A physiotherapist reviews every threshold** before any patient uses the app.

---

## Documentation

- **The technical guide** explains the whole project in simple words: the big picture, computer vision,
  machine learning, feedback, the software platform, the research paper, the plan and the team.
  - [English](AI_Physical_Therapy_Technical_Guide.pdf)
  - [Arabic](AI_Physical_Therapy_Technical_Guide_AR.pdf)
- **The proposal:** [AI_Physical_Therapy_Proposal.pdf](AI_Physical_Therapy_Proposal.pdf).
- **Every line of code explained,** in English and Arabic: [docs/code_explained/](docs/code_explained/README.md).
  - It covers all 50 code files: the prototype and its exercise files, the download script, the whole
    pipeline and `.gitignore`.
  - The pages are built from `docs/code_explained_src/`. The build also checks that every line of every
    code file is explained exactly once:

    ```bash
    python docs/code_explained_src/build_docs.py
    ```
- **Presentation:** the 17-slide deck sources are in [presentation/](presentation/README.md). The animated
  website version (English and Arabic) lives in its own repository:
  [AI-Physical-Therapy-Presentation](https://github.com/Fares-Ayman-1/AI-Physical-Therapy-Presentation).

---

## Tests

76 automated tests. They need no camera and no pytest, and they run from the project folder:

```bash
python prototype/tests/test_logic.py
python data_pipeline/tests/test_readers.py
python data_pipeline/tests/test_map.py
python data_pipeline/tests/test_clean.py
python data_pipeline/tests/test_cut_reps.py
python data_pipeline/tests/test_labels.py
python data_pipeline/tests/test_features.py
python data_pipeline/tests/test_split.py
```

- **Prototype tests:** simulated people doing good and bad repetitions; the tests check the counts and the
  mistakes found.
- **Pipeline tests:** small made-up inputs check the tricky parts. For example: rotation order, text
  encodings, mirror detection, spikes vs real movement, rep cutting, label rules, the app's formulas, and
  leakage in the split.
- **Real-data tests:** run when the datasets are on disk, and are skipped otherwise.

---

## Important limits

- **All thresholds and weights are examples.** A physiotherapist must confirm them before use with
  patients.
- **It is not a medical device.** It assists; it does not diagnose, and the physiotherapist makes every
  clinical decision.
- **The video stays on the computer.** The prototype processes it locally and never saves it, unless you
  pass `--save-video`.
- **A 2D camera sees flat.** An angle is right only when the joint faces the camera, so every exercise has
  a set camera position.
- **The training data is limited:**
  - most of it comes from depth sensors, not phone cameras;
  - the datasets are small, and mostly healthy people;
  - this is why the phone videos of MobiPhysio are kept for testing.
- **Some datasets are research-only** (see the data table).

---

## Team

|                       |                                                                                                                                                 |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| **Team**        | Fares Ayman Gaber · Sama El Moataz Bellah Mohammed · Malak Abdelaziz Shoaib · Sarah Abdullrahman Kamal El-Din · Mohamed Elsayed Ahmed Afify |
| **Instructor**  | Eng. Abdelrahman Elmashtoly                                                                                                                     |
| **Programme**   | Digital Egypt Pioneers Initiative (DEPI), Microsoft Machine Learning track                                                                      |
| **Workstreams** | computer vision · machine learning · clinical rules · backend · frontend · QA and deployment                                               |

## Credits

- **Datasets:**
  - UI-PRMD, IntelliRehabDS, KERAAL, ExeCheck, KIMORE, MobiPhysio, QEVD (Qualcomm) and FitAQA;
  - each dataset's README links to its source and paper.
- **Pose model:** MediaPipe Pose (Google).
- **KIMORE repetition annotations:** Abedi et al. (2023), used only as a local check of the cutter, not
  included here.
- **Ideas:** the MyoMechanix paper (mistake knowledge graph, weighted scoring).

## Licence

The code is released under the [MIT Licence](LICENSE). The MIT Licence covers only the code in this repository. Each dataset keeps its own licence (see the data table), and
none of the data is included in this repository.
