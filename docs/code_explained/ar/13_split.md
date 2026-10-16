<div dir="rtl" markdown="1">

# ‏13 — المرحلة 7 (SPLIT): التدريب والاختبار حسب الشخص

يجب أن يُحكم على النموذج بأشخاص **لم يرهم أبدًا**. إذا كان تكرار لشخص في التدريب وتكرار آخر **للشخص نفسه** في الاختبار، فقد يتعرف
النموذج على طريقة الشخص في الحركة بدل أن يحكم على الحركة. عندها تبدو نتيجة الاختبار أفضل مما هو النموذج فعلًا. هذا يسمّى **التسرّب**
(leakage).

لذلك تقسّم المرحلة 7 **الأشخاص**، لا العينات:
- كل عينات الشخص تذهب إلى قسم واحد: كل تكرار، ومنظر كاميرا، ومحاولة KIMORE، وتجربة KERAAL، ونسخة معكوسة في ExeCheck؛
- نحو 20% من أشخاص كل مجموعة بيانات يصبحون أشخاص اختبار، يُختارون داخل كل فئة (مثل أنواع مرضى KIMORE)، فيتشابه التدريب
  والاختبار؛
- أشخاص التدريب يُوزَّعون على 5 طيّات (folds)، لاختيار النماذج دون لمس أشخاص الاختبار؛
- وتُفحص كل قاعدة في كل مرة.

</div>

```
5_labels + 3_clean + 6_features  --assign() + check()-->  7_split/people.csv   (the source of truth)
                                                           7_split/samples.csv, sets.csv, scaler.json
```

<div dir="rtl" markdown="1">

---

**الملف:** [`data_pipeline/split.py`](../../../data_pipeline/split.py) — 245 سطرًا

## الأسطر 1–25 — التوثيق

</div>

```python
"""Phase 7 (SPLIT): train / test by PERSON, with person-grouped folds for validation - no leakage.

    python -m data_pipeline.split

Input: data/interim/5_labels (samples.csv, sets.csv), 3_clean (who belongs to which group) and
6_features/rep_features.csv (to fit the training-only scaler).
Output (data/interim/7_split/):
  people.csv    one row per person: dataset, group, split (train / test), fold (0-4 for train people)
  samples.csv   one row per sample: its person's split and fold (join key: sample_id)
  sets.csv      one row per recording: its person's split and fold (join key: set_id)
  scaler.json   mean / std of every rep_features number, fitted on TRAIN rows only
  report.md

Rules (agreed with the team):
  - the unit is the PERSON: all samples of a person - every rep, view, take, trial and ExeCheck mirror
    copy - are in one split, so a model is always tested on people it has never seen
  - MobiPhysio is test-only (our external test set)
  - about 20 % of each dataset's people are test people, drawn inside each group (KIMORE: healthy expert /
    non-expert / back pain / Parkinson / stroke; KERAAL: group 1A / 2A / 3; IRDS: ID range 1xx / 2xx / 3xx,
    whose meaning is not documented - used only to spread the groups evenly), so every group is in both
  - the other people get a fold 0-4 (person-grouped cross-validation): choose models with the folds, and
    look at the test people only once, at the end. Small datasets (ExeCheck 7 people) need the folds most
  - anything fitted on numbers (scaling, thresholds, feature choices) uses train rows only: fit_scaler()
  - fixed seed: running it again gives the same split
"""
```

<div dir="rtl" markdown="1">

- **3** — الأمر.
- **5–6** — المدخلات: جداول الوسوم، والمرحلة 3 (لمعرفة كل شخص وفئته)، والخصائص (للمُحجِّم).
- **7–12** — المخرجات. ‏`people.csv` هو مصدر الحقيقة؛ والجدولان الآخران ينسخان قسم كل شخص إلى عيناته وتسجيلاته فقط.
- **14–24** — القواعد المتفق عليها (مشروحة عند الكود أدناه):
  - الشخص هو الوحدة؛ و MobiPhysio للاختبار فقط؛
  - نحو 20% أشخاص اختبار داخل كل فئة؛
  - طيّات لأشخاص التدريب؛
  - الضبط على التدريب فقط؛ وبذرة عشوائية ثابتة.

## الأسطر 26–44 — الاستيراد والإعدادات

</div>

```python
from __future__ import annotations

import argparse
import json
import zlib

import numpy as np
import pandas as pd

from .cut_reps import by_recording
from .labels import read_tables
from .recording import INTERIM, load_dataset
from .report import ORDER, TITLES

SEED = 20261017
TEST_SHARE = 0.2
N_FOLDS = 5
TEST_ONLY = {"mobiphysio"}
OUT = INTERIM / "7_split"
```

<div dir="rtl" markdown="1">

- **30** — `zlib.crc32` تحوّل نصًا إلى رقم ثابت (يُستخدم للبذرة العشوائية، أدناه).
- **35–36** — من المراحل السابقة: تجميع المناظر حسب التسجيل، وقراءة جداول الوسوم بدقة.
- **40** — `SEED`: رقم ثابت، فيكون التقسيم نفسه في كل تشغيل.
- **41** — ‏20% من أشخاص كل فئة أشخاص اختبار.
- **42** — ‏5 طيّات لأشخاص التدريب.
- **43** — ‏MobiPhysio للاختبار فقط.
- **44** — مجلد المخرجات.

## الأسطر 47–63 — مَن في أي فئة

</div>

```python
# ---------------------------------------------------------------- who is in which group
def person_group(dataset: str, meta: dict) -> str:
    """The group used to spread people evenly over the splits."""
    if dataset in ("kimore", "keraal"):
        return str(meta.get("group", "all"))
    if dataset == "irds":
        return f"id_{meta.get('subject_id_prefix', '?')}xx"
    return "all"


def people_of(dataset: str) -> pd.DataFrame:
    """One row per person of a dataset (from phase 3: every recording, also those without samples)."""
    rows = {}
    for _, views in by_recording(load_dataset(dataset, "3_clean")).items():
        r = views[0]
        rows.setdefault(r.subject, {"subject": r.subject, "dataset": dataset, "group": person_group(dataset, r.meta)})
    return pd.DataFrame(sorted(rows.values(), key=lambda x: x["subject"]))
```

<div dir="rtl" markdown="1">

- **47** — تعليق فاصل.
- **50–51** — ‏KIMORE و KERAAL: الفئة التي حفظها القارئ (‏KIMORE: سليم خبير، غير خبير، ألم ظهر، باركنسون، سكتة؛ KERAAL: المجموعة
  ‏1A و 2A و 3).
- **52–53** — ‏IRDS: أول رقم في معرّف الشخص (‏1xx / 2xx / 3xx). معناه غير موثّق، فيُستخدم فقط لتوزيع الأشخاص بالتساوي، ولا يُعدّ
  أبدًا "مريضًا" أو "سليمًا".
- **54** — كل مجموعة بيانات أخرى: فئة واحدة.
- **59–63** — صف لكل شخص، مقروء من **المرحلة 3**. فيها كل تسجيل، حتى التي لم تجد فيها المرحلة 4 تكرارًا، فلا يُنسى أي شخص.
  مرتّب بالاسم فيكون الترتيب نفسه دائمًا.

## الأسطر 66–69 — `rng_for()`: مولّد عشوائي لا يتغير أبدًا

</div>

```python
# ---------------------------------------------------------------- the split
def rng_for(*parts) -> np.random.Generator:
    """A random generator that depends only on SEED and the given names (not on run order)."""
    return np.random.default_rng([SEED, zlib.crc32("/".join(map(str, parts)).encode())])
```

<div dir="rtl" markdown="1">

- **66** — تعليق فاصل.
- **69** — بذرة المولّد مكوّنة من `SEED` ورقم محسوب من أسماء مثل `"kimore/stroke/test"`.
  - فيكون السحب لفئة السكتة في KIMORE هو نفسه دائمًا، أيًّا كان ترتيب معالجة المجموعات أو الفئات، وأيًّا كان ما يتغير غير ذلك.
  - دالة `hash()` المدمجة في Python لا تصلح: فهي تتغير بين التشغيلات.

## الأسطر 72–94 — `assign()`: أشخاص الاختبار والطيّات لمجموعة بيانات واحدة

</div>

```python
def assign(people: pd.DataFrame) -> pd.DataFrame:
    """Add split and fold to one dataset's people."""
    people = people.sort_values("subject").reset_index(drop=True).copy()
    dataset = people.dataset.iloc[0]
    if dataset in TEST_ONLY:
        return people.assign(split="test", fold=pd.NA)
    split = pd.Series("train", index=people.index)
    for group, idx in people.groupby("group").groups.items():
        idx = list(idx)
        n_test = int(round(TEST_SHARE * len(idx)))
        if len(idx) >= 3:
            n_test = max(n_test, 1)                       # every group of 3+ people is in the test split too
        chosen = rng_for(dataset, group, "test").permutation(idx)[:n_test]
        split[chosen] = "test"
    people["split"] = split
    train = people[people.split == "train"]
    order = []                                            # spread every group over the folds
    for group, idx in sorted(train.groupby("group").groups.items()):
        order += list(rng_for(dataset, group, "folds").permutation(list(idx)))
    people["fold"] = pd.NA
    for i, k in enumerate(order):
        people.loc[k, "fold"] = i % N_FOLDS
    return people
```

<div dir="rtl" markdown="1">

- **74** — رتّب بالاسم: الأشخاص أنفسهم يعطون النتيجة نفسها دائمًا، بأي ترتيب للمدخلات (يتحقق اختبار من ذلك).
- **76–77** — مجموعة للاختبار فقط: الجميع اختبار، بلا طيّة.
- **78** — الجميع يبدأ كتدريب.
- **79–85** — داخل كل فئة:
  - اختر 20% من أشخاصها (مقرّبًا) للاختبار؛
  - الفئة التي فيها 3 أشخاص أو أكثر تعطي دائمًا شخص اختبار واحدًا على الأقل، فتظهر كل فئة في القسمين؛
  - الفئة التي فيها شخص أو شخصان تبقى في التدريب.
- **87–90** — الطيّات. اسرد أشخاص التدريب فئة فئة، وكل فئة بترتيب عشوائي. إعطاء الطيّات 0، 1، 2، 3، 4، 0، 1، … على طول هذه
  القائمة يوزّع كل فئة على كل الطيّات.
- **91–93** — أشخاص الاختبار بلا طيّة (NA).

> **بالأرقام.** فئة غير الخبراء الأصحاء في KIMORE فيها 27 شخصًا ← round(0.2 × 27) = 5 أشخاص اختبار. وفئة السكتة فيها 10 ← 2.
> والمجموعة 3 في KERAAL فيها 3 أشخاص ← round(0.6) = 1 (وقاعدة "واحد على الأقل" تتفق). ثم يأخذ أشخاص التدريب الـ 63 في KIMORE
> طيّات من 13 و 13 و 13 و 12 و 12 شخصًا.

## الأسطر 97–106 — `build()`

</div>

```python
def build() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    samples, sets = read_tables()
    names = [d for d in ORDER if d in set(sets.dataset)]
    people = pd.concat([assign(people_of(d)) for d in names], ignore_index=True)
    keep = ["subject", "split", "fold"]
    s = samples[["sample_id", "set_id", "dataset", "subject"]].merge(people[keep], on="subject", how="left")
    t = sets[["set_id", "dataset", "subject"]].merge(people[keep], on="subject", how="left")
    people["n_sets"] = people.subject.map(t.subject.value_counts()).fillna(0).astype(int)
    people["n_samples"] = people.subject.map(s.subject.value_counts()).fillna(0).astype(int)
    return people, s, t
```

<div dir="rtl" markdown="1">

- **98–100** — جداول الوسوم، وأشخاص كل مجموعة بقسمهم وطيّتهم.
- **101–103** — انسخ قسم كل شخص وطيّته إلى كل عيناته وتسجيلاته (`merge` على `subject`). هذا ما يجعل "شخص واحد = قسم واحد" صحيحًا
  بحكم البناء.
- **104–105** — كم تسجيلًا وعينة لكل شخص.

## الأسطر 109–131 — `check()`: كل قاعدة كفحص

</div>

```python
# ---------------------------------------------------------------- leakage checks
def check(people: pd.DataFrame, samples: pd.DataFrame, sets: pd.DataFrame) -> list[str]:
    """Every rule as a check. An empty list = no problem."""
    problems = []
    if people.subject.duplicated().any():
        problems.append("a person appears twice in people.csv")
    for name, df in (("samples", samples), ("sets", sets)):
        if df.split.isna().any():
            problems.append(f"{int(df.split.isna().sum())} {name} without a split")
        if (df.groupby("subject").split.nunique() > 1).any():
            problems.append(f"a person's {name} are in two splits")
    if (sets.groupby("set_id").split.nunique() > 1).any() or (samples.groupby("set_id").split.nunique() > 1).any():
        problems.append("the samples of one recording are in two splits")
    if (people[people.dataset.isin(TEST_ONLY)].split != "test").any():
        problems.append("a test-only dataset has training people")
    if people[people.split == "test"].fold.notna().any():
        problems.append("a test person has a fold")
    if people[people.split == "train"].fold.isna().any():
        problems.append("a training person has no fold")
    for d, p in people[~people.dataset.isin(TEST_ONLY)].groupby("dataset"):
        if len(p) >= 3 and not (p.split == "test").any():
            problems.append(f"{d}: no test person")
    return problems
```

<div dir="rtl" markdown="1">

- **109** — تعليق فاصل.
- **113–114** — الشخص يظهر مرة واحدة في `people.csv`.
- **115–119** — لكل عينة وتسجيل قسم، و**لا تقع عينات شخص في قسمين**.
- **120–121** — لا يُقسم أي تسجيل بين قسمين.
- **122–123** — ‏MobiPhysio بلا أشخاص تدريب.
- **124–127** — أشخاص الاختبار بلا طيّة؛ وكل أشخاص التدريب لهم طيّة.
- **128–130** — كل مجموعة فيها 3 أشخاص أو أكثر لها أشخاص اختبار.
- يتوقف الأمر بخطأ إن فشل أي فحص. والاختبارات تبني تقسيمات خاطئة عمدًا لتثبت أن الفحوص تكتشفها.

## الأسطر 134–149 — التحجيم بصفوف التدريب فقط

</div>

```python
# ---------------------------------------------------------------- training-only scaling
def fit_scaler(features: pd.DataFrame, split_of_sample: pd.Series) -> dict:
    """Mean and std of every numeric column, from TRAIN rows only (test rows never change it)."""
    train = features[features.sample_id.map(split_of_sample).eq("train")]
    num = train.select_dtypes("number")
    return {c: {"mean": float(num[c].mean()), "std": float(num[c].std()), "n": int(num[c].notna().sum())}
            for c in num.columns if num[c].notna().any()}


def apply_scaler(features: pd.DataFrame, scaler: dict) -> pd.DataFrame:
    """(value - train mean) / train std for every column the scaler knows (std 0 -> left unscaled)."""
    out = features.copy()
    for c, s in scaler.items():
        if c in out and s["std"] and np.isfinite(s["std"]):
            out[c] = (out[c] - s["mean"]) / s["std"]
    return out
```

<div dir="rtl" markdown="1">

- **134** — تعليق فاصل.
- **137** — احتفظ فقط بالصفوف التي تنتمي عينتها إلى شخص **تدريب**.
- **138–140** — المتوسط والانحراف المعياري لكل عمود رقمي، من هذه الصفوف فقط.
- **146–148** — `apply_scaler`: (القيمة − متوسط التدريب) ÷ انحراف التدريب. العمود الذي انحرافه 0 أو مجهول يُترك كما هو (القسمة على 0
  مستحيلة).

> **لماذا صفوف التدريب فقط؟** التحجيم يستخدم أرقام كل الصفوف التي يُضبط عليها. لو أُدخلت صفوف الاختبار، لكانت بيانات التدريب "تعرف"
> شيئًا عن أشخاص الاختبار (مثلًا متوسط زاوية ركبتهم). يغيّر اختبار صف اختبار إلى قيمة متطرفة ويتحقق أن المُحجِّم يبقى هو نفسه تمامًا.

## الأسطر 152–169 — `training_table()`: جداول جاهزة للمرحلة 8

</div>

```python
# ---------------------------------------------------------------- tables for training
def training_table(kind: str = "rep_labelled") -> pd.DataFrame:
    """Features + labels + split, already filtered by the phase 5 rules:
      rep_labelled    rep_features x samples, only rows with use_rep_labelled (verified per-rep labels)
      rep_unlabelled  rep_features x samples, only rows with use_rep_unlabelled (no label needed)
      set_score       sets with a verified set-level score (use_set_score); the model learns per SET
    The split and fold come from 7_split; nothing here is fitted."""
    split = pd.read_csv(OUT / "samples.csv")
    if kind == "set_score":
        _, sets = read_tables()
        sset = pd.read_csv(OUT / "sets.csv")[["set_id", "split", "fold"]]
        return sets[sets.use_set_score].merge(sset, on="set_id")
    samples, _ = read_tables()
    feats = pd.read_csv(INTERIM / "6_features" / "rep_features.csv", float_precision="round_trip")
    use = "use_rep_labelled" if kind == "rep_labelled" else "use_rep_unlabelled"
    lab = samples[samples[use]]
    lab = lab.drop(columns=[c for c in lab.columns if c in feats.columns and c != "sample_id"])
    return feats.merge(lab, on="sample_id").merge(split[["sample_id", "split", "fold"]], on="sample_id")
```

<div dir="rtl" markdown="1">

- **152** — تعليق فاصل.
- **154–158** — ثلاثة أنواع من الجداول، كل منها مُرشَّح مسبقًا بقواعد المرحلة 5:
  - ‏`rep_labelled`: وسوم مُتحقق منها على مستوى التكرار؛
  - ‏`rep_unlabelled`: لا حاجة لوسم؛
  - ‏`set_score`: تقييمات مجموعات مُتحقق منها، تُتعلَّم **لكل مجموعة**.
- **159** — قسم كل عينة.
- **160–163** — `set_score`: فقط المجموعات التي لها `use_set_score`، مع قسمها وطيّتها.
- **164–167** — الوسوم وخصائص كل عينة؛ واحتفظ فقط بالعينات التي تسمح بها القاعدة المختارة (`use_rep_labelled` أو
  `use_rep_unlabelled`). الملفات متعددة التكرارات وتقطيعات دوران الحوض لا تدخل أبدًا.
- **168** — احذف من جدول الوسوم الأعمدة الموجودة أصلًا في الخصائص (`dataset` و `exercise` و …)، فلا يكون في الربط أعمدة مكررة.
- **169** — الخصائص + الوسوم + القسم، مربوطة على `sample_id`.

## الأسطر 172–218 — `report()`

</div>

```python
# ---------------------------------------------------------------- report
def report(people: pd.DataFrame, samples: pd.DataFrame, sets: pd.DataFrame, problems: list[str]) -> str:
    labels, set_labels = read_tables()
    lab = samples.merge(labels[["sample_id", "correct", "use_rep_labelled"]], on="sample_id")
    rows, groups = [], []
    for d in [x for x in ORDER if x in set(people.dataset)]:
        p, s = people[people.dataset == d], lab[lab.dataset == d]
        row = {"Dataset": TITLES[d]}
        for sp in ("train", "test"):
            row[f"People {sp}"] = int((p.split == sp).sum())
            row[f"Samples {sp}"] = int((s.split == sp).sum())
            ok = s[(s.split == sp) & s.use_rep_labelled]
            row[f"Correct share {sp}"] = f"{ok.correct.mean():.0%} of {len(ok)}" if len(ok) else "-"
        tr = p[p.split == "train"]
        row["Train people per fold"] = "/".join(str(int((tr.fold == k).sum())) for k in range(N_FOLDS))
        rows.append(row)
        for g, q in p.groupby("group"):
            groups.append({"Dataset": TITLES[d], "Group": g, "People": len(q), "Test people": int((q.split == "test").sum())})
    sc = set_labels[set_labels.use_set_score].merge(sets[["set_id", "split"]], on="set_id")
    score = sc.groupby(["dataset", "split"]).score.agg(["size", "mean"]).round(1)
    md = ["# Phase 7 (SPLIT) report", "", "Made by `python -m data_pipeline.split`.", "",
          "## Checks", "",
          "**All leakage checks passed.**" if not problems else "**Problems:** " + "; ".join(problems), "",
          "- every person is in one split only; every recording's samples are in one split",
          "- MobiPhysio is test-only; test people have no fold; every training person has one",
          "- every dataset with 3+ people has test people; every group of 3+ people too", "",
          "## Split", "", pd.DataFrame(rows).to_markdown(index=False), "",
          "- **Correct share**: among the per-rep labelled rows (`use_rep_labelled`), how many are correct - the "
          "train and test splits should look alike.",
          f"- **Folds**: training people are spread over {N_FOLDS} person-grouped folds (choose models with "
          "them); test people are looked at only once, at the end.", "",
          "### Groups", "", pd.DataFrame(groups).to_markdown(index=False), "",
          "IRDS groups are the ID ranges 1xx / 2xx / 3xx; their meaning is not documented, they only spread "
          "people evenly.", "",
          "### Set-level scores (learned per set)", "", score.to_markdown(), "",
          "## Known limits", "",
          "- KERAAL groups 2A and 3 are both healthy volunteers and may include the same people; the dataset "
          "gives no way to link them, so a person could be in train under one id and in test under the other.",
          "- Phase 3 and 4 settings (cleaning limits, rep cutter) were chosen on all data - but never with a "
          "quality label, so they cannot leak correct / incorrect or scores; the cutter's accuracy numbers are "
          "in-sample.",
          f"- Small datasets give few test people (ExeCheck {int((people[people.dataset == 'execheck'].split == 'test').sum())}, "
          f"UI-PRMD {int((people[people.dataset == 'uiprmd'].split == 'test').sum())}): report test results per "
          "dataset, and use the folds for model choices.", ""]
    out = OUT / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)
```

<div dir="rtl" markdown="1">

- **172** — تعليق فاصل.
- **174–175** — وسوم كل عينة، لمقارنة التدريب والاختبار.
- **177–187** — صف لكل مجموعة، للتدريب والاختبار:
  - الأشخاص والعينات؛
  - نسبة العينات الصحيحة بين الصفوف ذات الوسوم على مستوى التكرار (يجب أن يتشابه التدريب والاختبار)؛
  - كم شخص تدريب في كل طيّة.
- **188–189** — الفئات: الأشخاص وأشخاص الاختبار لكل فئة.
- **190–191** — تقييمات المجموعات: كم مجموعة ومتوسطها، لكل مجموعة بيانات وقسم.
- **192–215** — نص Markdown:
  - نتيجة الفحص وما فُحص؛
  - الجداول؛
  - الحدود المعروفة، ومنها خطر KERAAL ‏2A / 3، وأرقام القاطع داخل العينة، وقلة أشخاص الاختبار في المجموعات الصغيرة.
- **216–218** — اكتب `report.md`.

## الأسطر 221–241 — `main()`

</div>

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    people, samples, sets = build()
    problems = check(people, samples, sets)
    people.to_csv(OUT / "people.csv", index=False)
    samples.to_csv(OUT / "samples.csv", index=False)
    sets.to_csv(OUT / "sets.csv", index=False)
    feats_path = INTERIM / "6_features" / "rep_features.csv"
    if feats_path.exists():
        feats = pd.read_csv(feats_path, float_precision="round_trip")
        scaler = fit_scaler(feats, samples.set_index("sample_id").split)
        (OUT / "scaler.json").write_text(json.dumps(scaler, indent=1), encoding="utf-8")
    for d in [x for x in ORDER if x in set(people.dataset)]:
        q = people[people.dataset == d]
        print(f"=== {d}: {int((q.split == 'train').sum())} train people, {int((q.split == 'test').sum())} test people")
    print("checks:", "all passed" if not problems else problems)
    print("report:", report(people, samples, sets, problems))
    if problems:
        raise SystemExit(1)
```

<div dir="rtl" markdown="1">

- **225–226** — ابنِ التقسيم وافحصه.
- **227–229** — احفظ الجداول الثلاثة.
- **230–234** — اضبط المُحجِّم على صفوف التدريب في `rep_features.csv` واحفظه.
- **235–239** — اطبع سطرًا لكل مجموعة، ونتيجة الفحص، والتقرير.
- **240–241** — أي مشكلة ← اخرج بخطأ، فلا يمر تقسيم خاطئ أبدًا بصمت.

## الأسطر 244–245

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **244–245** — شغّل `main()` عند تشغيل الملف مباشرة.

---

## الخلاصة
- التقسيم **حسب الشخص**، فيُختبر النموذج دائمًا على أشخاص لم يرهم أبدًا. نحو 20% من كل فئة أشخاص اختبار، و MobiPhysio للاختبار فقط.
- أشخاص التدريب يأخذون 5 طيّات مقسّمة حسب الشخص لاختيار النماذج. وأشخاص الاختبار يُستخدمون مرة واحدة، في النهاية.
- كل قاعدة تُفحص في كل تشغيل، والاختبارات تكسر القواعد عمدًا لتثبت أن الفحوص تعمل.
- التحجيم يُضبط على صفوف التدريب فقط. و `training_table()` تعطي المرحلة 8 جداول تتبع مسبقًا قواعد وسوم المرحلة 5.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
