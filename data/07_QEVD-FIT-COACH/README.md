# Dataset 07 of 09 — QEVD-FIT-COACH

**Qualcomm Exercise Video Dataset — live fitness coaching part**

| | |
|---|---|
| **Role in our project** | RESEARCH (home webcam workout videos with exercise start/end times) |
| **Useful for us?** | ⚠️ Partly — our Kaggle copy has **no coach comments** (see the box below) |
| **Can we get it?** | 🔑 Yes, but it needs a free account:<br>• Kaggle copy → free Kaggle account (1.55 GB)<br>• official one → free Qualcomm account + accept license<br>The download script **cannot** do this for you (login). |
| **Size** | 1.47 GB zip (Kaggle copy: 100 videos) — ✅ downloaded · 2.9 GB on disk (zip + unzipped) |
| **License** | Qualcomm "Data License Agreement – Research Use": research only, **no** commercial use.<br>(The Kaggle page says "MIT", but that was set by the person who re-uploaded it. The original Qualcomm license is the one that counts.) |

---

## 1. What is it? (in simple words)

People did a full home workout (4–6 exercises, about 3.5 minutes) in front of a webcam.
In the **official** version, a fitness coach's comments were written down with the exact time
they should be said: praise when the movement is good, and a correction when there is a mistake.
So it shows what a good coach says, and also **when** and **how often**.

Our free Kaggle copy has the same kind of videos, but **without** those comments (see section 2).

## 2. Quick facts (official Qualcomm numbers)

| | |
|---|---|
| QEVD-FIT-COACH | 149 workout videos (~3.5 min each) |
| QEVD-FIT-COACH Benchmark | 74 workout videos (different people), for testing |
| Feedback | 7,500+ timed coach comments on long videos |
| Camera | webcam, people at home |
| Published | 2024, Qualcomm AI Research (NeurIPS 2024) |

**Our Kaggle copy** is a re-upload of the "CVPR 2025 competition" part.

> ⚠️ **Checked after download:** despite its name, `feedbacks_long_range.json` has **no coach
> comments**. For each video it only lists the exercises (in order) and when each exercise
> starts and ends. The coach comments were the competition's hidden answers.
> To study real coach feedback we need the **official** QEVD-FIT-COACH from Qualcomm (option C below).

## 3. What is inside this folder

```
archive.zip                                     the Kaggle download (1.47 GB)
raw/QEVD-FIT-COACH-Competition-CVPR2025/
  README.md                                     short description from the uploader
  feedbacks_long_range.json                     100 entries, one per video:
                                                  exercises, exercise_start_timestamps,
                                                  exercise_end_timestamps (seconds),
                                                  long_range_video_file, video_timestamps
  long_range_videos/0000.mp4 ... 0099.mp4       100 workout videos (~3.5 min, ~6 exercises each)
  long_range_videos/0000_timestamps.npy ...     time (seconds) of every video frame
```

23 different exercises; the most common are good mornings, air jump rope, jumping jacks,
toe toucher stretches, shoulder gators and squat kicks. There are also left/right stretches
(deltoid, quad) and squat jumps / walking lunges.

## 4. How we use it in our project

- Test our pose pipeline on **real home webcam videos** (different rooms, light, clothes).
- Test **automatic exercise detection**: the start/end times tell us exactly when each exercise
  happens, so we can check if our app finds the right exercise at the right time.
- Rep counting on squat-type exercises (squat kicks, squat jumps) as extra test videos.
- ❌ **Cannot** be used to study coach timing or coach sentences (no comments in this copy).
  Our feedback manager ([`prototype/pt_demo/feedback.py`](../../prototype/pt_demo/feedback.py))
  keeps its hand-chosen numbers until we get the official version.
- **Not** used to train the error classifier (it is fitness, not rehab).

## 5. Watch out ⚠️

- Research-only license: fine for the graduation project, not for a product.
- Fitness exercises, not rehabilitation.
- English only.

## 6. How to download it (you must do this yourself — the script cannot log in)

**Option A — Kaggle website (easiest)**

1. Sign in at https://www.kaggle.com (free account).
2. Open https://www.kaggle.com/datasets/martinp77/qevd-fit-coach
3. Click **Download** (1.55 GB zip).
4. Unzip it into `data/07_QEVD-FIT-COACH/raw/`

**Option B — Kaggle command line** (if you set up your own Kaggle API token)

```bash
pip install kaggle
```
```bash
kaggle datasets download -d martinp77/qevd-fit-coach -p "data/07_QEVD-FIT-COACH/raw" --unzip
```

**Option C — official full version** (149 + 74 videos)

https://www.qualcomm.com/developer/software/qevd-dataset → sign in with a Qualcomm account →
accept the research license → Downloads

## 7. Where it comes from

- **Official:** https://www.qualcomm.com/developer/software/qevd-dataset
- **Kaggle:** https://www.kaggle.com/datasets/martinp77/qevd-fit-coach
- **Paper:** https://arxiv.org/abs/2407.08101

**Cite:**
Panchal, S., Bhattacharyya, A., Berger, G., Mercier, A., et al. (2024). *What to Say and When to
Say it: Live Fitness Coaching as a Testbed for Situated Interaction.* NeurIPS 2024 (Datasets and
Benchmarks). arXiv:2407.08101
