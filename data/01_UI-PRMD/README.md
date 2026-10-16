# Dataset 01 of 09 — UI-PRMD

**University of Idaho – Physical Rehabilitation Movements Data Set**

| | |
|---|---|
| **Role in our project** | TRAINING (main "correct vs incorrect" dataset) |
| **Useful for us?** | ✅ Yes — very useful |
| **Can we get it?** | ✅ Yes — free, direct download, no account needed |
| **Size** | 1.26 GB (7 files) · 7.35 GB on disk after unzipping |
| **License** | PDDL 1.0 = public domain, free for any use (even commercial) |

---

## 1. What is it? (in simple words)

10 healthy people did 10 physiotherapy exercises, 10 times each.
They did every exercise **twice**: once **correctly** and once on purpose **incorrectly**.

Two systems recorded them at the same time:

- **Vicon** — a lab motion-capture system (very accurate, many cameras + markers)
- **Kinect** — a Microsoft depth camera (cheaper, less accurate)

There is no normal video. The data is numbers: where each body joint is (**positions**)
and how much each joint is bent (**angles**), for every frame.

## 2. Quick facts

| | |
|---|---|
| People | 10 (all healthy) |
| Exercises | 10 |
| Repetitions | 10 per exercise per person, correct **and** incorrect |
| Sensors | Vicon (39 joints) + Kinect v2 (22 joints) |
| Data | joint positions (millimetres) and joint angles (degrees) |
| Labels | correct / incorrect (+ quality score 0–1 in "Reduced Data") |
| File format | text files, comma separated (`.txt`) and CSV |
| Published | 2018, University of Idaho (USA) |

## 3. The 10 exercises

| Code | Exercise | In our app |
|---|---|---|
| m01 | Deep squat | ✅ `squat` |
| m02 | Hurdle step | |
| m03 | Inline lunge | |
| m04 | Side lunge | |
| m05 | Sit to stand | |
| m06 | Standing active straight leg raise | |
| m07 | Standing shoulder abduction | ✅ `shoulder_abduction` |
| m08 | Standing shoulder extension | |
| m09 | Standing shoulder internal-external rotation | |
| m10 | Standing shoulder scaption | |

## 4. What is inside this folder

```
archives/                              the original files from Zenodo
  Movements.zip                    271 MB   full recordings, CORRECT (10 reps in one file)
  Segmented Movements.zip          207 MB   the same, cut into one file per repetition
  Incorrect Movements.zip          278 MB   full recordings, INCORRECT
  Incorrect Segmented Movements.zip 214 MB  the same, one file per repetition
  Reduced Data.zip                 288 MB   cleaned subset + quality scores (see below)
  UI-PRMD Visualize.zip            0.3 MB   MATLAB code to draw the skeletons
  README.md                        8 kB     the authors' own description
raw/                                   the same files, unzipped (6.1 GB, 10,150 files)
  Movements/                       Kinect/ and Vicon/, each with Angles/ and Positions/
  Segmented Movements/             same layout
  Incorrect Movements/             same layout
  Incorrect Segmented Movements/   same layout
  Reduced Data/                    Correct Movements/, Incorrect Movements/, Data and Scores csv/
  UI-PRMD Visualize/               MATLAB drawing code
```

**How to read a file name**

| File name | Meaning |
|---|---|
| `m04_s06_positions.txt` | movement 4 (side lunge), subject 6, positions |
| `m04_s06_e10_angles.txt` | … repetition (episode) 10, angles |
| `m05_s04_e03_angles_inc.txt` | `_inc` = **incorrect** version |

- One row = one frame (one moment in time).
- Columns = the joints one after another (x, y, z for positions; 3 angles per joint for angles).
  The joint order is in `UI-PRMD Visualize/Animation.m` (Waist, Spine, Chest, Neck, Head, ...).
- Some files separate numbers with commas, others with spaces.

> ⚠️ **The Kinect positions are RELATIVE** (each joint = offset from its parent joint; only the
> waist is absolute). The body must be rebuilt with the joint angles. The authors' `Animation.m`
> combines the angles in the order Z·Y·X, which **breaks the legs** (the feet move ~42 cm during a
> squat; the authors themselves say the lower body "looks unnatural"). We tested all 36 options:
> the order **Z·X·Y** keeps the feet still (~6 cm) and gives the same arms. Our reader
> (`data_pipeline/readers/uiprmd.py`) does this for you.

**"Reduced Data"** = only Vicon angles, only segmented repetitions, bad repetitions removed,
**plus a movement-quality score for every repetition**. The authors used it to train their
deep-learning scoring model.

## 5. How we use it in our project

- Train the classifier "is this repetition correct or not?"
  (Kinect skeleton → our common 13-joint skeleton → joint angles).
- Learn normal angle ranges for deep squat (m01) and shoulder abduction (m07) —
  2 of the 3 exercises already in our prototype.
- Test the rep counter: the full (unsegmented) files contain exactly 10 repetitions,
  so we know the right answer.
- Train a score model (predict 0–1 quality) with "Reduced Data".

## 6. Watch out ⚠️

- Only 10 people, all healthy. No real patients.
- "Incorrect" only says **wrong**; it does not say **what** is wrong (no error type, no body part).
  For that we use [KERAAL](../03_KERAAL/README.md) and [ExeCheck](../04_ExeCheck/README.md).
- 3D lab skeletons are not the same as MediaPipe's 2D camera points.
  Convert everything to the common 13-joint skeleton and use angles.
- Vicon data for m03, subject 3 is missing (Kinect data is there).
- **Subjects s07 and s10 do every one-side movement (m06–m10) with the LEFT side**; the other 8
  use the right side (measured on the data; the authors only say "a different arm/leg").
  Our reader stores the real side in `meta["side"]`.
- Always split train/test **by person**, never by repetition.

## 7. Where it comes from

- **Page:** https://zenodo.org/records/23104965
- **DOI:** 10.5281/zenodo.23104965
- **Download:**
  ```bash
  python data/download_data.py 01
  ```

**Cite:**
Vakanski, A., Jun, H.-p., Paul, D., Baker, R. (2018). *A Data Set of Human Body Movements for
Physical Rehabilitation Exercises.* Data, 3(1), 2. https://doi.org/10.3390/data3010002
