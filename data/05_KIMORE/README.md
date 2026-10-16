# Dataset 05 of 09 — KIMORE

**KInematic assessment of MOvement and clinical scores for Remote monitoring of physical rEhabilitation**

| | |
|---|---|
| **Role in our project** | TRAINING (real patients + clinicians' **scores**) |
| **Useful for us?** | ✅ Yes — very useful (the only one with clinical scores) |
| **Can we get it?** | ⚠️ Partly:<br>• skeleton + scores: ✅ free Google Drive folder<br>• depth video: ✅ same folder (we skip it)<br>• colour (RGB) video: only by e-mail + signed agreement |
| **Size** | skeleton CSV + score files: 0.47 GB, 1,982 files (downloaded)<br>+ depth videos: about 9 GB more (optional, 279 videos) |
| **License** | free for research; cite the paper; the RGB videos need a signed End User License Agreement (EULA) |

---

## 1. What is it? (in simple words)

78 people did 5 low-back exercises in front of a Kinect v2 camera.

- **34 are patients** (stroke, Parkinson's disease, back pain).
- 44 are healthy (17 "experts" who know the exercises + 27 "non-experts").

Clinicians gave every person a **score** for every exercise.
This is the only dataset we have where we can learn to predict a clinical score,
not only "correct / incorrect".

## 2. Quick facts

| | |
|---|---|
| People | 78 — **CG** (healthy controls): Expert 17, NotExpert 27 · **GPP** (patients): BackPain 8, Parkinson 16, Stroke 10 |
| Exercises | 5 (Es1 – Es5) |
| Sensor | Microsoft Kinect v2 (25 joints) |
| Data | 3D joint positions + joint orientations + time stamps per frame (CSV); depth video (`.avi`) |
| Labels | clinical scores per exercise (Excel files) |
| Published | 2019, IEEE Transactions on Neural Systems and Rehabilitation Engineering (Università Politecnica delle Marche, Italy) |

## 3. The 5 exercises

| Code | Exercise | In our app |
|---|---|---|
| Es1 | Lifting of the arms | close to our shoulder exercises |
| Es2 | Lateral tilt of the trunk, arms extended | |
| Es3 | Trunk rotation | |
| Es4 | Pelvis rotations on the transverse plane | |
| Es5 | Squatting | ✅ `squat` |

## 4. What is inside this folder

```
raw/                     a copy of the Google Drive tree (only the files we chose)
  CG/Expert/E_ID1/Es1/
      Raw/JointPosition<date_time>.csv      3D position of the 25 joints, per frame
      Raw/JointOrientation<date_time>.csv   rotation of each joint, per frame
      Raw/TimeStamp<date_time>.csv          time of every frame
      Raw/depth<date_time>.avi              depth video (only with --extra)
      Label/ClinicalAssessment_E_ID1.xlsx   the clinical scores
      Label/SuppInfo_E_ID1.xlsx             extra information about the person
  CG/NotExpert/NE_ID../...
  GPP/BackPain/B_ID../...
  GPP/Parkinson/P_ID../...
  GPP/Stroke/S_ID../...
_drive_index.json        list of all files in the Drive folder (made by the download
                         script, so it does not have to search again)
```

**`JointPosition*.csv`** — one row per frame; for each of the 25 Kinect joints 4 numbers:
x, y, z (metres) and tracking state (2 = tracked).

**`ClinicalAssessment_*.xlsx`** (one row per person):

| Column | Meaning |
|---|---|
| `clinical TS Ex#1..5` | total score for each exercise |
| `clinical PO Ex#1..5` | primary-outcome part |
| `clinical CF Ex#1..5` | control-factor part |

TS = PO + CF. Example: stroke patient S_ID1, exercise 1: TS 27 = PO 3 + CF 24.
Higher = better. Check the exact ranges in the paper.

**`SuppInfo_*.xlsx`** — Subject ID, Group, Age, Gender.
The same two Excel files are repeated in every Es folder of a person.

## 5. How we use it in our project

- Train the **score** model: movement → clinician-like score (regression).
- Check that our own session score goes up and down together with the clinicians' score (correlation).
- Real patients with different diseases → test that the app is fair to people who move slowly
  or with limits.
- Squat (Es5) and arm lifting (Es1) match our prototype.

## 6. Watch out ⚠️

- Kinect 3D is not MediaPipe 2D: convert to our common 13-joint skeleton.
- The scores are per exercise (per session), not per repetition. The pipeline keeps them **at set level**
  (`data/interim/5_labels/sets.csv`, `score_scope = set`). The repetitions cut from a set get **no** score:
  `rep_score` is empty, `rep_score_status = set_level_only`.
- Some recordings may have missing or noisy frames; check before training.
- The Drive has a few files twice (same name, same folder; we keep one) and an extra `Es6`
  folder for NE_ID1 and NE_ID2. Ignore `Es6`.
- **9 exercise folders hold 2–4 takes** (`JointPosition<date_time>.csv` more than once). The earlier ones
  are false starts or retakes (e.g. S_ID5 Es1: 2 s, then 41 s), so the reader keeps the **last** take
  (found on 2026-10-16).
- Each recording is a **set** of about 5 repetitions (arm lifting about 6, pelvis rotation about 10);
  phase 4 of the pipeline cuts them into single repetitions.
- **Rep annotations (optional, local only):** researchers marked the start and end of every repetition on
  the KIMORE videos (Abedi et al. 2023, https://github.com/abediai/repetition-segmentation, folder
  "Kimore Segmentation Annotations"). We use their two CSV files only to **check** our rep cutter. The
  repository has no license file, so they sit in `rep_annotations/`, which is in `.gitignore` (never
  uploaded). Their times follow the RGB video clock, which differs from the skeleton clock by up to ~10 s.
- Not every recording has a depth video.
- Split train/test **by person** (never the same person in both).
- To ask for the RGB videos, one of us must e-mail the authors and sign the EULA
  (contact details are in the paper).

## 7. Where it comes from

- **Drive:** https://drive.google.com/drive/folders/1b1anGzSytePiCUyoz8AlGMV2G54e_ZeC
  (CG = healthy controls, GPP = patients)
- **Paper:** https://ieeexplore.ieee.org/document/8736767
- **Download:**
  ```bash
  python data/download_data.py 05            # CSV + Excel only
  python data/download_data.py 05 --extra    # + depth videos, ~9 GB
  ```

**Cite:**
Capecci, M., Ceravolo, M. G., Ferracuti, F., Iarlori, S., Monteriù, A., Romeo, L., Verdini, F. (2019).
*The KIMORE Dataset: KInematic Assessment of MOvement and Clinical Scores for Remote Monitoring of
Physical REhabilitation.* IEEE TNSRE, 27(7), 1436–1448. https://doi.org/10.1109/TNSRE.2019.2923060
