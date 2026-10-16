# Dataset 04 of 09 — ExeCheck

**From the paper "ExeChecker: Where Did I Go Wrong?" (Boston University)**

| | |
|---|---|
| **Role in our project** | TRAINING (tells **which joint** is wrong) |
| **Useful for us?** | ✅ Yes — very useful |
| **Can we get it?** | ✅ Yes — free Dropbox link, no account needed |
| **Size** | 48 GB in total. We downloaded only the processed data: 139 MB (processed_dataset) + 32 kB (processing_scripts) · 0.75 GB on disk |
| **License** | CC BY 4.0 (as written in the paper) — check again before any commercial use |

---

## 1. What is it? (in simple words)

7 healthy people did 10 rehabilitation exercises, recorded by an **Azure Kinect**
(a depth camera that also gives a 3D skeleton).

Every person did every exercise **twice**: once correctly and once with typical patient
**mistakes** (5 repetitions each). So for every mistake we have a "correct twin" of the same
person to compare with.

For each exercise the authors list the common mistakes and the **"Joints of Attention"** =
the joints that show the mistake.

The same team's earlier app (ExerciseCheck) is used with Parkinson's disease patients at a
Boston University clinic, but the people recorded in **this** dataset are healthy.

## 2. Quick facts

| | |
|---|---|
| People | 7 (healthy) |
| Exercises | 10 |
| Repetitions | 5 correct + 5 incorrect per exercise per person |
| Sensor | Microsoft Azure Kinect (RGB-D video + 3D body tracking, 32 joints, positions + orientations) |
| Labels | correct / incorrect pairs, list of mistakes per exercise, joints of attention, repetition start/end |
| Published | arXiv Dec 2024, ECCV workshop proceedings 2025 |

## 3. The 10 exercises and their mistakes (from the authors' table)

[L] = done with the left side

| # | Exercise | Common mistakes | In our app |
|---|---|---|---|
| 0 | Arm circle | hunched shoulders; arms not straight | |
| 1 | Forward lunge [L] | leaning forward; knee past the toe; right knee slams the ground | |
| 2 | High knee raise [L] | upper body unstable; knee not high enough; foot dropped too fast | |
| 3 | Hip abduction [L] | upper body tilts to the other side | |
| 4 | Leg extension [L] | leaning forward; leg not fully extended | |
| 5 | Shoulder abduction | arms raised unequally + head tilt; hunched shoulders | ✅ (shrug error) |
| 6 | Shoulder external rotation [L] | elbow not kept close to the body | |
| 7 | Shoulder flexion | arms not raised equally high | |
| 8 | Side step squat [L] | upper body rotates; leaning forward | |
| 9 | Squat | knees go inward (valgus); back not upright and straight | ✅ (trunk error) |

## 4. What is inside this folder

```
archives/processed_dataset.zip    139 MB
archives/processing_scripts.zip   32 kB
raw/processed_dataset/            the data the authors used in their paper:
                                  cut into repetitions and mirrored (left <-> right)
  execheck/xsub_v6/               ExeCheck (99 MB)
  uiprmd/xsub/                    the same processing for UI-PRMD, dataset 01 (516 MB)
    seg_data_joint_train.npy / _val.npy    skeleton arrays (NumPy)
    seg_label_train.pkl / _val.pkl         their labels (Python pickle)
    triplets/                              correct/incorrect pairs for training
raw/processing_scripts/
  RepSeg.csv                      where each repetition starts and ends
  joints32_all.txt                names of the 32 Azure Kinect joints
  joints21_handfoot.txt           the 21-joint subset they used
  joints17.txt                    a 17-joint subset
  label.txt                       exercise labels
  gendata.py, split_train_val.py, augmentation.py
                                  the authors' Python code to build the dataset
```

- **"xsub"** = split by person (cross-subject): train and val have different people.
- **How the authors prepared these arrays** (read in `gendata.py`; our reader handles all of it):
  - each rep sits in a 160-frame slot; shorter reps are followed by **zeros** (padding, not stretching)
  - rotated upright, pelvis of the first frame at (0,0,0), divided by the pelvis–neck length;
    in the saved arrays **y points down**
  - smoothed with a low-pass filter (7.5 Hz); recorded at 30 fps
  - names starting with `m` (e.g. `m0-squat-correct-R1`) are **mirror copies** of person 0
- **Not downloaded:** `raw_data` (48 GB) = the original RGB-D videos (`.mkv`) and the skeleton
  files (`.json`) of every person. Download only if we need the videos later.

## 5. How we use it in our project

- Train the "which joint is wrong" part, so the app can point at the problem
  ("your left knee …") instead of only saying "wrong".
- Squat and shoulder abduction are in our prototype, and their mistakes
  (back not upright, hunched shoulders) are the same ones our rules check.
- The mistake table is a ready-made, expert list for our knowledge base
  (`prototype/exercises/*.json`).
- `RepSeg.csv` = known repetition boundaries → test our rep counter.

## 6. Watch out ⚠️

- Only 7 people, all healthy, mistakes made on purpose.
- Azure Kinect skeleton (32 joints) is different from MediaPipe (33 points):
  convert to our common 13-joint skeleton.
- The processed data is already mirrored; remember this when you count samples or split the data.
- Split train/test **by person**.

## 7. Where it comes from

- **Page:** https://www.cs.bu.edu/faculty/betke/ExeChecker
- **Dropbox:** https://www.dropbox.com/scl/fo/afw5kn4tq12sd7t22nib9/AGmMX0ogpzWtmUxqy2JXGvE?rlkey=utbatchbzwfafj5zg82xkp2cz&dl=0
- **Code:** https://github.com/EvenGu/ExeChecker
- **Paper:** https://arxiv.org/abs/2412.10573
- **Download:**
  ```bash
  python data/download_data.py 04
  ```

**Cite:**
Gu, Y., Patel, M., Betke, M. (2025). *ExeChecker: Where Did I Go Wrong?*
European Conference on Computer Vision (ECCV) workshops, Springer, pp. 340–355.
