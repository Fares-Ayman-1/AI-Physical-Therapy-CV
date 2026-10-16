# Dataset 06 of 09 — MobiPhysio

**A 2D smartphone video dataset of physiotherapy exercises**

| | |
|---|---|
| **Role in our project** | TESTING (the closest to how our app will really be used) |
| **Useful for us?** | ✅ Yes — very useful for testing |
| **Can we get it?** | ✅ Yes — free, Harvard Dataverse, no account needed |
| **Size** | 159 GB in total (3,686 videos, about 43 MB each) — too big.<br>We downloaded the scores file + a small test set: 53 videos, 0.99 GB. More can be added any time. |
| **License** | CC0 1.0 = public domain, free for any use (the article itself is CC BY 4.0) |

---

## 1. What is it? (in simple words)

58 people filmed with a normal **smartphone** doing 9 physiotherapy exercises, from 3 sides
(front, left, right). The videos were also recorded in "bad" real-life conditions:
low light, shaking camera, something blocking the view, low resolution.

Three certified physiotherapists watched every video and gave it a **score (0–100)**
with a checklist questionnaire.

This is exactly our situation: a 2D phone camera at home + a physio's opinion.

## 2. Quick facts

| | |
|---|---|
| People | 58 (39 male, 19 female) |
| Videos | 3,686 (`.mp4`), one exercise per video |
| Exercises | 9 active range-of-motion exercises (E01 – E09) |
| Camera | smartphone, 2D; 3 angles: front / left / right |
| Conditions | 7 variations (light, jitter, occlusion, resolution) |
| Labels | score 0–100 from 3 physiotherapists (+ their average) |
| Published | 2025 on Harvard Dataverse; article in *Data in Brief* 2026 (East West University, Bangladesh + partners) |

## 3. The 9 exercises

| Code | Exercise | In our app |
|---|---|---|
| E01 | Abduction | ✅ `shoulder_abduction` |
| E02 | Adduction | |
| E03 | Lateral rotation | |
| E04 | Medial rotation | |
| E05 | Circumduction | |
| E06 | Wrist extension | |
| E07 | Hip joint flexion | |
| E08 | Both leg flexion | |
| E09 | Back extension | |

## 4. How to read a file name

Example: `E01_P02_AF_VFL_GM.mp4`

| Part | Meaning |
|---|---|
| `E01` | exercise E01 – E09 |
| `P02` | person number (P25, P44, P51, P54 were removed by the authors) |
| `AF` | camera angle: `AF` front, `AL` left, `AR` right |
| `VFL` | variation: `VFL` full light, `VML` medium light, `VLL` low light, `VLJ` low jitter, `VHJ` high jitter, `VO` occlusion, `VLR` low resolution |
| `GM` | gender: `GM` male, `GF` female |

## 5. What is inside this folder

```
raw/MobiPhysio.md                           the authors' description
raw/Physiotherapist Exercise Marking .csv   THE SCORES (0.5 MB)
raw/videos/*.mp4                            our test set (see below)
```

**The scores file** has 3 rows per video, one per physiotherapist:

```
Video Name | Judge | Primary Factors 1-4 | Control Factors 1-3 |
Total Mark | On scale of 100 | Average Score | Rounded average
```

The average of the 3 judges is written on the first row of each video.

**Our test set** (downloaded: 53 videos, 0.99 GB):

| Videos | What | Why |
|---:|---|---|
| 45 | E01 Abduction, **front** camera, **full light**, every person | test our `shoulder_abduction` exercise against the physios' scores |
| 8 | person P02, front camera, full light, the other 8 exercises | one example of every exercise |

With `--extra`: front camera + full light for all 9 exercises (266 videos, about 5 GB in total,
so 4.1 GB more).

## 6. How we use it in our project

- **Final test** of the whole app on real phone videos (not for training, so the test stays fair).
- Compare our score with the physiotherapists' score (correlation, MAE).
- Robustness test: does the app still work in low light, with a shaking camera,
  or when something blocks the view?
- Check which camera side works best for each exercise.

## 7. Watch out ⚠️

- Do not download everything (159 GB). Pick by exercise / angle / variation.
- Mostly upper-body exercises; no squat.
- Not every person did every exercise.
- A score belongs to the **whole video**. The pipeline keeps it at set level (`sets.csv`,
  `score_scope = set`); the repetitions cut from a video get no score of their own.
- **Scores exist only for people P01–P24** (3,010 of the 3,686 videos, checked on 2026-10-10).
  Videos of P26–P62 have no physiotherapist score. Of our 53 test videos, **32 have a score**
  (24 E01 videos + 8 of P02); the other 21 can only be used for pose / rep-count checks.
  To get more scored test videos, pick people P01–P24 (e.g. E01 front camera in the other light /
  jitter / occlusion variations).
- If we ever train on it: split **by person** (the authors suggest 70% / 10% / 20% of the people
  for train / validation / test).

## 8. Where it comes from

- **Data:** https://doi.org/10.7910/DVN/XSI0QN (Harvard Dataverse)
- **Article:** https://www.sciencedirect.com/science/article/pii/S2352340926001885 (DOI 10.1016/j.dib.2026.112635)
- **Download:**
  ```bash
  python data/download_data.py 06            # scores + ~1 GB test set
  python data/download_data.py 06 --extra    # + front/full-light set
  ```

**Cite:**
- Iqbal, M. T. B., et al. (2025). *MobiPhysio.* Harvard Dataverse. https://doi.org/10.7910/DVN/XSI0QN
- Iqbal, M. T. B., et al. (2026). *MobiPhysio: A 2D video dataset of physiotherapy exercises for
  AI-driven assessment and monitoring.* Data in Brief. https://doi.org/10.1016/j.dib.2026.112635
