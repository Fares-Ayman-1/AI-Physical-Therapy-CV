# Dataset 02 of 09 — IntelliRehabDS (IRDS)

**A dataset of physical rehabilitation movements**

| | |
|---|---|
| **Role in our project** | TRAINING (real patients, upper-body exercises) |
| **Useful for us?** | ✅ Yes — very useful |
| **Can we get it?** | ✅ Yes — free, direct download, no account needed |
| **Size** | 199 MB (skeleton files only — what we downloaded) · 0.77 GB on disk<br>+ 41 GB of depth images that we do **not** need |
| **License** | CC BY 4.0 = free for any use, just cite the authors |

---

## 1. What is it? (in simple words)

29 people did simple arm/shoulder exercises in front of a Kinect camera:
**15 are real patients** and 14 are healthy.
Some patients did the exercises **sitting** on a chair or in a **wheelchair**.
Every repetition was checked by two people and marked **correct** or **incorrect**.

The data is the 3D skeleton (25 joints) for every frame, plus the 2D position of each joint
in the camera image.

## 2. Quick facts

| | |
|---|---|
| People | 29 (15 patients + 14 healthy) |
| Exercises | 9 gestures (numbered 0 to 8) |
| Sensor | Microsoft Kinect v2 (25 joints) |
| Data | 3D joint positions + 2D image positions, per frame |
| Labels | 1 = correct, 2 = incorrect (two annotators) |
| Body position | standing, sitting on a chair, or wheelchair |
| File format | text / CSV |
| Published | 2020 on Zenodo, paper in the journal *Data* in 2021 |

## 3. The 9 gestures (label in the file name)

The side below is the side of the **person's own body that moves** (measured on the data):

| Label | Gesture | Side that moves | In our app |
|---|---|---|---|
| 0 | Elbow flexion | **right** | ✅ `elbow_flexion` |
| 1 | Elbow flexion | **left** | ✅ `elbow_flexion` |
| 2 | Shoulder flexion | **right** | |
| 3 | Shoulder flexion | **left** | |
| 4 | Shoulder abduction | **right** | ✅ `shoulder_abduction` |
| 5 | Shoulder abduction | **left** | ✅ `shoulder_abduction` |
| 6 | Shoulder forward elevation | both | |
| 7 | Side tap | **right** | |
| 8 | Side tap | **left** | |

> ⚠️ **Checked on 2026-10-16:** the side is the **opposite** of the left/right we first took from the
> paper's list ("0 = elbow flexion left"). In gesture 0 the right elbow bends 119° and the left only 3°;
> all 8 one-side gestures are reversed the same way, so the paper names sides from the camera's point
> of view. Our reader (`data_pipeline/readers/irds.py`) uses the person's own side, as above.

## 4. What is inside this folder

```
archives/SkeletonData.zip   199 MB   all skeleton files
archives/readme.txt                  the authors' own description
raw/SkeletonData/                    unzipped (0.57 GB, 5,182 files)
  RawData/      each line: timestamp, then for each of the 25 joints:
                joint name, tracked status, 3D x y z, 2D x y
  Simplified/   the same files with only the 3D numbers:
                25 joints x (x, y, z) = 75 numbers per line
```

**How to read a file name**

```
SubjectID_DateID_GestureLabel_RepetitionNumber_CorrectLabel_Position.txt
```

| Part | Meaning |
|---|---|
| SubjectID | the person |
| DateID | the recording session |
| GestureLabel | 0–8 (table above) |
| RepetitionNumber | which repetition |
| CorrectLabel | 1 = correct, 2 = incorrect |
| Position | standing / sitting (chair or wheelchair) |

**Joint order in `Simplified/` (Kinect v2)**

```
SpineBase, SpineMid, Neck, Head,
ShoulderLeft, ElbowLeft, WristLeft, HandLeft,
ShoulderRight, ElbowRight, WristRight, HandRight,
HipLeft, KneeLeft, AnkleLeft, FootLeft,
HipRight, KneeRight, AnkleRight, FootRight,
SpineShoulder, HandTipLeft, ThumbLeft, HandTipRight, ThumbRight
```

**Not downloaded:** `DepthImages*.zip` (10 files, about 41 GB). We work with skeletons,
so the depth pictures are not needed.

## 5. How we use it in our project

- Train the correct/incorrect classifier on **real patients**
  ([UI-PRMD](../01_UI-PRMD/README.md) has only healthy people).
- Elbow flexion and shoulder abduction = 2 of the 3 exercises already in our prototype.
- Seated and wheelchair recordings help the app work for patients who cannot stand.
- The 2D image positions are closer to what our phone/webcam camera sees.

## 6. Watch out ⚠️

- Upper body only, simple movements.
- Labels say correct/incorrect, not **what** is wrong.
- Patient 217 stopped in the middle of the recording; the authors left this person out
  of their own analysis. Do the same.
- Kinect 3D is not MediaPipe 2D: convert to our common 13-joint skeleton.
- Split train/test **by person**.

## 7. Where it comes from

- **Page:** https://zenodo.org/records/4610859
- **DOI:** 10.5281/zenodo.4610859
- **Paper:** https://www.mdpi.com/2306-5729/6/5/46
- **Download:**
  ```bash
  python data/download_data.py 02
  ```

**Cite:**
Miron, A., Sadawi, N., Ismail, W., Hussain, H., Grosan, C. (2021). *IntelliRehabDS (IRDS) —
A Dataset of Physical Rehabilitation Movements.* Data, 6(5), 46.
