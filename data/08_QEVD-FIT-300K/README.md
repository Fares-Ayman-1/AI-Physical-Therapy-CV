# Dataset 08 of 09 — QEVD-FIT-300K

**Qualcomm Exercise Video Dataset — short labelled clips part**

| | |
|---|---|
| **Role in our project** | RESEARCH (only needed for the videos of [FitAQA](../09_FitAQA/README.md), dataset 09) |
| **Useful for us?** | ⚠️ Sometimes — only if we test FitAQA questions on videos |
| **Can we get it?** | 🔑 Yes, but only with a free Qualcomm account and after accepting their research license. The download script **cannot** do this (login + license acceptance). |
| **Size** | very large (part of QEVD's 474+ hours of video). Do **not** download it all — take only the clips you need. **Not downloaded.** |
| **License** | Qualcomm "Data License Agreement – Research Use": research only, **no** commercial use |

---

## 1. What is it? (in simple words)

About 289,000 short videos (2–10 seconds) of people doing fitness exercises at home in front
of a webcam. Every exercise was recorded in about 10 **variations**: different speeds,
**common mistakes**, and modified forms.

Each clip has one or more labels in the form `<exercise> - <detail>`.
The detail can be a speed (like `speed=1.50 rps`), a mistake, a variation, or `no obvious issue`.
The full list is in the "QEVD-FIT-300K Classes" file.

There are also 14,000 clips of everyday actions (drinking, waving, sitting).

## 2. Quick facts (official Qualcomm numbers)

| | |
|---|---|
| Clips | 289k exercise clips + 14k everyday-action clips |
| Exercises | 148, each with ~10 variations (incl. mistakes) |
| Extra labels | 1M+ question-answer pairs, 650k+ coach feedbacks (these come with the QEVD-FIT-COACH download) |
| Whole QEVD | 474+ hours of video |
| Camera | webcam, people at home |
| Published | 2024, Qualcomm AI Research |

## 3. What should be in this folder

Nothing yet. We do **not** download it now.

If we need it later, put only the selected clips in `raw/`.
FitAQA uses 1,551 of these clips; their names are in FitAQA's files, column `video_name`,
where `dataset` = `QEVD-FIT-300k`.

## 4. How we could use it

- Watch FitAQA's questions together with the real video clips.
- Example clips of squat mistakes from many different people and rooms →
  extra test videos for our squat rules.
- **Not** part of our main training plan (fitness, not rehabilitation).

## 5. Watch out ⚠️

- Research-only license.
- Huge: download only the clips you really need.
- Fitness, not rehabilitation: patients move differently.

## 6. How to download it (you must do this yourself)

1. Go to https://www.qualcomm.com/developer/software/qevd-dataset
2. Sign in (free Qualcomm account).
3. Read and accept "Data License Agreement – Research Use".
4. Open **Downloads**. First download only the small "QEVD-FIT-300K Classes" file
   (the list of all exercises and variations) and save it in this folder.
5. Download video parts only if the team decides it needs them.

## 7. Where it comes from

- **Official:** https://www.qualcomm.com/developer/software/qevd-dataset
- **Paper:** https://arxiv.org/abs/2407.08101

**Cite:**
Panchal, S., et al. (2024). *What to Say and When to Say it: Live Fitness Coaching as a Testbed
for Situated Interaction.* NeurIPS 2024 (Datasets and Benchmarks). arXiv:2407.08101
