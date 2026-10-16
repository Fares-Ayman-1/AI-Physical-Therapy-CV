# Dataset 09 of 09 — FitAQA

**A Benchmark of Fitness Action Quality Assessment**

| | |
|---|---|
| **Role in our project** | RESEARCH (a ready list of 38 form errors in 6 groups) |
| **Useful for us?** | ✅ Yes — for organising our error list (knowledge base) |
| **Can we get it?** | ✅ Yes — free, Hugging Face, no account needed |
| **Size** | 1.4 MB (questions and labels only — **no** videos) |
| **License** | Apache 2.0 for these files (free for any use). The videos belong to other datasets with their own rules. |

---

## 1. What is it? (in simple words)

A test set of **questions** about exercise videos, made with sports-science experts, to check
if AI models can judge exercise form. There are two kinds:

- multiple-choice questions about one short clip (what can you see? is it done correctly?)
- "find the seconds" questions: at what times does a given error happen?

The most useful part for us: the experts made **one common list of 38 typical form errors**,
grouped into **6 quality dimensions** (the short explanations are ours):

| Dimension | Meaning |
|---|---|
| alignment | body parts in the right line/position (e.g. knee over toe) |
| symmetry | left and right side doing the same |
| stability | body steady, no wobbling or swinging |
| coordination | body parts moving together at the right moment |
| tempo | speed and rhythm (e.g. too fast) |
| completeness | full range of motion (e.g. not deep enough) |

Our prototype already uses these dimension names: every error in
`prototype/exercises/*.json` has a `"dimension"` field (squat: completeness, alignment, tempo).

## 2. Quick facts

| | |
|---|---|
| QA questions | 5,512 |
| ↳ perception | 2,562 (what can you see in the clip?) |
| ↳ judgement | 2,562 (is it done correctly?) |
| ↳ temporal grounding | 388 (when does the error happen? 526 time segments) |
| Videos referred to | 2,219 (**not** included) |
| Exercises | 30 bodyweight exercises |
| Form-error types | 38, in 6 dimensions |
| Published | 2026 (arXiv 2608.08736) |

## 3. What is inside this folder

```
raw/README.md                     the authors' description (includes the 38-error table)
raw/LICENSE                       Apache 2.0 text
raw/manifest.json                 counts and file list
raw/preprocess.py                 how they cut the long videos into clips
raw/assets/fitaqa_statistics.png  a picture with the statistics
raw/data/multiple_choice/test-00000-of-00001.parquet       5,124 rows
raw/data/temporal_grounding/test-00000-of-00001.parquet      388 rows
```

**Main columns** (`multiple_choice`): `question_id`, `task` (perception / judgement),
`dataset` (video source), `video_name`, `action_name` (exercise), `form_error` (error label),
`question`, `options`, `gold` (right answer), `correct_form_option`.
`temporal_grounding` also has `error_detail`, and `gold` = list of `{start, end}` seconds.

**Read it in Python:**

```python
import pandas as pd

df = pd.read_parquet("data/09_FitAQA/raw/data/multiple_choice/test-00000-of-00001.parquet")
print(df["action_name"].value_counts())
print(df.explode("form_error")["form_error"].value_counts())   # the error list
```

## 4. Where the videos come from (not included)

| Source | Clips | Where to get it |
|---|---:|---|
| QEVD-FIT-300k | 1,551 | [dataset 08](../08_QEVD-FIT-300K/README.md) (Qualcomm account) |
| QEVD-FIT-COACH (3 parts) | 243 | [dataset 07](../07_QEVD-FIT-COACH/README.md) |
| EgoExo-Fitness | 183 | |
| Kinetics-700 | 186 | |
| UCF101 | 56 | |

## 5. How we use it in our project

- Use the 38 errors and 6 dimensions as the **structure** of our error knowledge base,
  so every exercise uses the same names.
- Copy good, clear error descriptions into our feedback messages.
- Group the error report for the therapist by dimension (e.g. "most problems: completeness").
- **Not** used to train our models (no skeletons, no videos here).

**The full list** of the 38 errors (number, dimension, name, example) is in
[`raw/README.md`](raw/README.md), section "Unified Form-Error Taxonomy".

**Our prototype errors and the closest FitAQA error:**

| Our error | Exercise | FitAQA error | FitAQA dimension |
|---|---|---|---|
| `incomplete_rom` | all 3 | 34 Insufficient Range of Motion | Completeness |
| `trunk_lean` | squat | 10 Excessive Hip Flexion (torso leans too far forward) | Alignment |
| `trunk_lean` | shoulder abduction | 28 Trunk Instability (closest) | Stability (*) |
| `shoulder_shrug` | shoulder abduction | 15 Excessive Scapular Elevation | Alignment (*) |
| `upper_arm_drift` | elbow flexion | 24 Incorrect Movement Trajectory | Alignment |
| `body_swing` | elbow flexion | 32 Momentum-Driven Execution | Tempo (*) |
| `too_fast` | all 3 | 32 Momentum-Driven Execution or 31 Loss of Eccentric Tempo Control | Tempo |

(*) Our JSON files use a different dimension here (`trunk_lean` in shoulder abduction = alignment;
`shoulder_shrug` and `body_swing` = stability). Decide with the physiotherapist which naming to follow.

## 6. Watch out ⚠️

- Fitness exercises, not rehabilitation.
- Videos are not included; to use them you need datasets 07/08 and others.
- It is a **test** set only (split = `test`); there is no training split.
- Do not reshuffle the answer options if you ever run the benchmark.

## 7. Where it comes from

- **Page:** https://huggingface.co/datasets/Kelly0510/FitAQA
- **Paper:** https://arxiv.org/abs/2608.08736
- **Download:**
  ```bash
  python data/download_data.py 09
  ```

**Cite:**
*FitAQA: A Benchmark of Fitness Action Quality Assessment for Multimodal Large Language Models* (2026).
arXiv:2608.08736
