# Dataset 03 of 09 — KERAAL

**KinesiothErapy and Rehabilitation for Assisted Ambient Living** (low back pain rehabilitation dataset)

| | |
|---|---|
| **Role in our project** | TRAINING (best labels: **what** is wrong, **where**, and **when**) |
| **Useful for us?** | ✅ Yes — very useful |
| **Can we get it?** | ✅ Yes — free, direct download, no account needed |
| **Size** | about 25 GB in total. We downloaded only the **labelled** parts: 10.5 GB (groups 1A + 2A + 3) · 23 GB on disk |
| **License** | CC BY-NC-SA = free for research and study, **not** for commercial use, and shared work must keep the same license |

---

## 1. What is it? (in simple words)

Patients with low back pain did 3 rehabilitation exercises in a real clinical study in France
(2017–2019). A small robot (Poppy) showed them the exercises.
A rehabilitation doctor watched the recordings and wrote down for each one:

- is it correct or not?
- **what** is the error (error label)?
- **which body part** causes the error?
- **when** does the error start and end (seconds)?

This is the most detailed error labelling of all our datasets.

It has normal **video** and several skeletons, including **BlazePose**
(the model inside MediaPipe Pose, the same one our app uses).

> ⚠️ **Checked on 2026-10-16: the authors' BlazePose files do NOT line up with the videos.**
> Drawn on the video frames, the skeleton is shifted and squeezed sideways. Compared with our own
> MediaPipe on 6 videos: the vertical position matches, but the horizontal one is squeezed to
> 65–97 % and shifted by up to 19 % of the image — differently in every video. That would ruin every
> arm angle. So our reader runs **our own MediaPipe on the KERAAL videos** instead (same model as
> the app, with visibility values; it also recovers the 2 recordings whose BlazePose files are empty).

## 2. Quick facts

| | |
|---|---|
| People | 12 patients with low back pain + 9 healthy people (+ the healthy volunteers of group 3) |
| Exercises | 3 |
| Data | RGB video, Kinect 3D skeleton (25 joints), OpenPose 2D, BlazePose (MediaPipe 33 points), Vicon (group 3 only) |
| Labels | correct/incorrect, error type, body part, start/end time |
| Published | IJCNN 2024 (IMT Atlantique + CHRU Brest, France) |

## 3. The 3 exercises

| Code | Exercise |
|---|---|
| CTK | Hiding face |
| ELK | Flank stretch |
| RTK | Torso rotation |

They are not in our prototype yet. They are good "Level 2" exercises for back pain.

## 4. The 5 groups (the dataset is split by group)

| Group | Who | Labels? | Recordings | Size | We took it? |
|---|---|---|---:|---:|---|
| 1A | patients, coached by the robot | ✅ full | 249 | 1.47 GB | ✅ downloaded |
| 1B | patients, coached by the robot | ❌ | 1,631 | 13.2 GB | |
| 2A | healthy adults, coached by the robot | ✅ full | 51 | 0.35 GB | ✅ downloaded |
| 2B | healthy adults, coached by the robot | ❌ | 151 | 1.38 GB | |
| 3 | healthy people making errors **on purpose** (+ Vicon) | ✅ error label | 540 | 8.71 GB | ✅ downloaded |

We take only the labelled groups. 1B and 2B have no labels, so they help only for
unsupervised learning (not in our plan).

## 5. What is inside this folder

```
archives/group1A.tar.xz, group2A.tar.xz, group3.tar.xz
archives/readme_files_format.txt           the authors' description of the formats
raw/group1A/  (1,502 files)
raw/group2A/  (308 files)
  annotatorA/   labels from annotator A   (.anvil = XML files made with
  annotatorB/   labels from annotator B    the Anvil video-annotation tool)
  blazepose/    the authors' BlazePose skeleton (.json) - misaligned, see section 1
  kinect/       Kinect 3D skeleton, 25 joints, positions + orientations (.txt)
  openpose/     OpenPose 2D skeleton, COCO format (.json)
  videos/       the videos (.mp4, 480x360)
raw/group3/   (2,700 files, 9.8 GB)
  blazepose/, kinect/, openpose/   540 files each (same formats as above)
  vicon/        Vicon skeleton, 17 targets, position + quaternion (.txt)
  videos/       the videos (.avi, 960x544)
  (no annotator folders: the label is inside the file name, see below)
```

**Group 3 labels** (perfectly balanced, 180 recordings per exercise):

| Label in file name | Meaning | Recordings per exercise |
|---|---|---:|
| `C` | correct | 45 |
| `E1B1` … `E3B3` | error type 1–3 × body part 1–3 (9 classes) | 15 each = 135 |

Example: `G3-BP-CTK-P1T1-Unknown-E2B3-4.json` = group 3, BlazePose, exercise CTK,
participant 1 trial 1, error type 2 on body part 3, recording 4.
**What the codes mean** (checked on 2026-10-16 in the authors' annotation guide,
`annotate_videos/LabellisationDesVideos_fr.pdf` in https://github.com/nguyensmai/KeraalDataset, in French;
our copy, 534 KB, is in `archives/`, which is not uploaded):

- The doctor gave three labels:
  1. the overall label: **Correct**, **Incorrect**, **Incomplete** (the exercise was not finished) or
     **Motionless** (the patient did not move);
  2. the worst error: its type, body part and severity (light / gross);
  3. the start and end time of each error.
- The body parts are named: left arm, right arm, both arms, spine.
- Error 1–3 are explained for two exercises:

| Exercise | Error 1 | Error 2 | Error 3 |
|---|---|---|---|
| torso rotation (RTK, "Rotation du tronc") | the arm(s) not raised to horizontal | the torso not turned enough | lifts the buttocks off the chair and leans to the side during the rotation |
| flank stretch (ELK, "Étirements latéraux") | the arm that is not raised is not kept along the body | no lean to the side to stretch the flank | lifts the buttocks off the chair and leans too far |

**Not explained by the guide**, so the pipeline keeps only the raw codes:
- **Hiding face (CTK):** the guide's third exercise is called "Respiration" (arms raised, elbows at 90°).
  It matches CTK only by elimination, so CTK's errors are not decoded.
- **Group 3's `Bodypart1–3`:** the guide does not number body parts.
- **Group 3's Error numbers:** the guide does not say whether they follow the same table.

**How to read a file name** — example `G1A-Kinect-CTK-R1-Brest-022.txt`

| Part | Meaning |
|---|---|
| `G1A` | group (G1A / G2A) |
| `Kinect` | modality: `Kinect`, `BP` (BlazePose), `OP` (OpenPose), `Anon` (anonymised video) |
| `CTK` | exercise (CTK / ELK / RTK) |
| `R1` | participant code |
| `Brest` | clinic (Brest / Roscoff) |
| `022` | recording number (the same in every folder) |

Labels have no modality part: `annotatorA/G1A-CTK-R1-Brest-022.anvil`.
So the video, the skeletons and the labels of one recording can be matched.

## 6. How we use it in our project

- Train the **error type** model (not only correct/incorrect).
- Train the **body part** model → lets the app say "your **left arm** is …".
- The start/end times teach **when** an error happens inside a repetition.
- We run our own MediaPipe on the videos: same model and format as the app, no conversion problem.
- The videos let us run **our own** pipeline (MediaPipe) and compare.

## 7. Watch out ⚠️

- **"Incomplete" is not "Incorrect".** Our phase-1 reader counts Incomplete as incorrect. So in 3
  recordings where one annotator said Incomplete and the other Incorrect, it reads "agree, incorrect".
  The pipeline's phase 5 works from the annotators' original answers instead:
  - different answers → no label (65 recordings), with both answers kept;
  - both Incomplete or both Motionless → a class of its own (24 recordings), not correct and not incorrect.
- **One recording = one execution of the exercise, not a set.** The dataset page also says each recording
  is "a repetition of an exercise", and we checked it on the videos (2026-10-16):
  - hiding face: raise the hands, hold about 10 s, lower;
  - flank stretch and torso rotation: one side, then the other.

  So the pipeline keeps each recording whole as one repetition, and the error start/end times stay valid.
- In groups 1A/2A the person often stands with the **back to the camera**, and the video already has
  the authors' red skeleton drawn on it.
- Non-commercial license: OK for the graduation project; for a product we must retrain
  without it or ask the authors.
- Only 3 exercises, all for the lower back.
- Videos are small (480×360) in groups 1–2.
- Two annotators labelled the same recordings; check how often they agree before trusting a label.
- Use `https://` links. On our Internet line the plain `http://` links were redirected to the
  provider's (TE) page instead of the file.
- Split train/test **by person**.

## 8. Where it comes from

- **Page:** https://keraal.enstb.org/KeraalDataset.html
- **Code:** https://github.com/nguyensmai/KeraalDataset
- **Files:** https://keraal.enstb.org/data/group1A.tar.xz (also group1B, group2A, group2B, group3, readme_files_format.txt)
- **Download:**
  ```bash
  python data/download_data.py 03            # groups 1A + 2A
  python data/download_data.py 03 --extra    # + group 3
  ```

**Cite:**
Nguyen, S. M., Devanne, M., Remy-Neris, O., Lempereur, M., Thepaut, A. (2024).
*A Medical Low-Back Pain Physical Rehabilitation Database for Human Body Movement Analysis.*
International Joint Conference on Neural Networks (IJCNN).
