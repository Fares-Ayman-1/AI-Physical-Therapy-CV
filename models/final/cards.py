"""The model cards (guide 00 §9): models/cards/<model>.md, one per final model, written from the saved models and
the phase 10 results. Purpose, inputs (names and order), output, training data, testing, results with
intervals, known weaknesses, licences of the data, model_version, date.
"""
from __future__ import annotations

import json

import pandas as pd

from models.common import data as D
from models.common.report import md_table

CARDS = D.MODELS / "cards"
DATE = "2026-11-28"
LICENCES = {"uiprmd": "UI-PRMD: PDDL", "irds": "IntelliRehabDS: CC BY 4.0", "execheck": "ExeCheck: CC BY 4.0",
            "keraal": "KERAAL: CC BY-NC-SA (non-commercial; a model trained on it inherits this)",
            "kimore": "KIMORE: the authors' terms (not checked for commercial use)"}


def training_counts(t: pd.DataFrame, extra: dict | None = None) -> pd.DataFrame:
    tr = t[t.split == "train"]
    g = tr.groupby("dataset").agg(rows=("subject", "size"), people=("subject", "nunique"))
    for k, f in (extra or {}).items():
        g[k] = tr.groupby("dataset").apply(f, include_groups=False)
    return g.reset_index()


def inputs_block(cols: list[str], note: str) -> list[str]:
    return [f"{len(cols)} inputs, in this order ({note}):", "", "<details><summary>the list</summary>", "",
            ", ".join(f"`{c}`" for c in cols), "", "</details>", ""]


def licences(datasets) -> str:
    return "; ".join(LICENCES[d] for d in sorted(set(datasets)) if d in LICENCES)


def card(name: str, title: str, md: list[str]) -> None:
    CARDS.mkdir(parents=True, exist_ok=True)
    text = "\n".join([f"# Model card: {title}", ""] + md + [f"Date: {DATE}. Numbers: `models/reports/"
                                                            "phase10_final.md` (test people, used once).", ""])
    (CARDS / f"{name}.md").write_bytes(text.encode("utf-8"))


def write_all(pred: dict, res: dict) -> None:
    from . import load as LD
    q, r = D.quality_table(), D.recognition_table()
    a, cal = LD.load_a()
    A = res["a"]
    card("model_a_quality", "model A, rep quality", [
        "**Purpose.** For every finished rep: the probability that it is incorrect. The app shows "
        "quality = 100 x (1 - probability) per rep.", "",
        "**model_version:** `quality-1.0` (bundle `models-2026-11-13`; phase 2 LightGBM + phase 4 calibration).", "",
        *inputs_block(a["cols"], "the rep's 184 summaries, the number of frames, the duration, the exercise family and "
                      "the camera; one-hot inside the model"),
        "**Output.** p_incorrect (calibrated, sigmoid); incorrect when p >= the exercise's threshold "
        f"({json.dumps(cal['thresholds'])}).", "",
        "**Training data.** Labelled reps of the training people, both camera views, ExeCheck mirror copies "
        "included:", "", md_table(training_counts(q, {"incorrect": lambda x: int(x.incorrect.sum())})), "",
        "**Testing.** Choices on 5 person-grouped folds; the test people once (phase 10); MobiPhysio as a rank "
        "check.", "",
        "**Results (test people, 95 % person bootstrap):**", "", md_table(A["by_family"]), "",
        f"MobiPhysio: Spearman rho {A['mobi']['rho']:.2f} between the mean quality per set and the physiotherapists' "
        f"score ({A['mobi']['sets']} abduction sets).", "",
        "**Known weaknesses.** Lab data (Kinect turned into 2D views, healthy volunteers acting mistakes) against "
        "patients on phones; elbow flexion (IRDS only) and knee extension (an ExeCheck stand-in, 1 test person) have "
        "little data; the datasets' idea of \"incorrect\" is not a physiotherapist's judgement. An aid, not a "
        "verdict.", "",
        f"**Licences of the data.** {licences(q.dataset)}.", ""])

    B = res["b"]
    b6 = json.loads((D.ARTIFACTS / "recognition_advanced" / "final.json").read_text(encoding="utf-8"))
    card("model_b_recognition", "model B, exercise recognition", [
        "**Purpose.** Which exercise is being done (the 6 app exercises or other), from a 2-second window, to "
        "warn when the patient does another exercise than the planned one.", "",
        "**model_version:** chosen `recognition-phase6` (B-5a: phase 3 LightGBM + phase 6 ST-GCN with pre-training, "
        "probabilities averaged, temperature "
        f"{b6['calibration']['temperature']:.3f}); NOT exported yet: the app runs `recognition-1.0` (phase 3 "
        "LightGBM, bundle models-2026-11-13).", "",
        "**Inputs.** The LightGBM part: the 184 summaries of the centred 60-frame window (30 fps). The ST-GCN part: "
        "the same window of the 13 joints (x, y, their speeds and a \"not seen\" mask: 65 channels, torso units).", "",
        f"**Output.** Probabilities of {', '.join(LD.B_CLASSES)} (in this order).", "",
        "**Training data.** Every usable rep of the training people except the look-alike exercises "
        "(scaption, forward elevation), both views:", "",
        md_table(training_counts(r[~r.lookalike])), "",
        "**Testing.** 5 person-grouped folds; the test people once; MobiPhysio (phone video, never trained on).", "",
        "**Results (test people, look-alikes left out):**", "", md_table(B["summary"]), "",
        md_table(B["per_class"]), "", "MobiPhysio:", "", md_table(B["mobi"]), "",
        "**Known weaknesses.** Some exercises come from one dataset only, so the model can learn the dataset; "
        "knee extension is a stand-in (standing leg extension); front-view squats and side-view abductions are "
        "harder. Trust the phone-video checks more than the lab test.", "",
        f"**Licences of the data.** {licences(r.dataset)}.", ""])

    C = res["c1"]
    c = LD.load_c1()
    from models.mistakes import table as TB
    tc = TB.error_table()
    tc = tc[tc.split == "train"]
    top = tc.subject.value_counts()
    card("model_c1_keraal_errors", "model C1, KERAAL error types (research)", [
        "**Purpose.** Research only: which of KERAAL's three error codes an incorrect rep has. Not used by the app "
        "(KERAAL's codes are not the app's mistake codes; model C2, on the team's recordings, was cancelled).", "",
        "**model_version:** `mistakes-c1-1.0` (phase 8, C1-1 logistic regression, C = "
        f"{c['params']['C']}, one model per exercise).", "",
        *inputs_block(c["cols"], "the rep's 184 summaries, the number of frames and the duration"),
        "**Output.** Probabilities of Error1, Error2, Error3.", "",
        f"**Training data.** KERAAL training people's incorrect reps with a verified code ({len(tc)} reps, "
        f"{tc.subject.nunique()} people; {top.index[0]} has {int(top.iloc[0])}).", "",
        "**Testing.** Leave-one-person-out (phase 8); the KERAAL test people once (mainly one person).", "",
        "**Results (test people):**", "", md_table(C["table"]), "",
        "**Known weaknesses.** In the groups whose codes are explained (1A/2A) each exercise has almost one code, "
        "so the model partly learns the group; in group 3 the codes are not documented. Below chance on group 3 in "
        "phase 8.", "",
        f"**Licences of the data.** {LICENCES['keraal']}.", ""])

    Dd = res["d"]
    d = LD.load_d()
    from models.clinical import sets as S
    t_all, _ = S.set_table()
    trs = t_all[t_all.split == "train"]
    card("model_d_clinical", "model D, clinical score (KIMORE TS)", [
        "**Purpose.** A clinical score (KIMORE's TS, 10-50) for a set of one exercise. In the app since 3 Dec 2026 for "
        "the mini squat and the shoulder raises, shown to the physiotherapist only as a trial.", "",
        "**model_version:** `clinical-d1-1.0` (phase 7, D-2a LightGBM).", "",
        *inputs_block(d["cols"], "set aggregates of the reps' summaries (mean, spread), the number of reps, the "
                      "duration, the moving joint's range, and the KIMORE exercise"),
        "**Output.** TS on KIMORE's scale: 10 to 50 (PO + CF, 0-25 each), not 0-100.", "",
        f"**Training data.** {len(trs)} scored KIMORE training sets ({trs.subject.nunique()} people, "
        f"{trs.exercise.nunique()} exercises).", "",
        f"**Testing.** 5 person-grouped folds; the {Dd['table'].iloc[0]['sets']} test sets "
        f"({Dd['table'].iloc[0]['people']} people) once; MobiPhysio rank check.", "",
        "**Results (test sets):**", "", md_table(Dd["table"]), "",
        f"Healthy vs patients (ROC-AUC of the predicted TS): {Dd['auc']:.2f}; inside the healthy groups rho "
        f"{Dd['inside']['healthy']:.2f}, inside the patients rho {Dd['inside']['patients']:.2f}. MobiPhysio "
        f"abduction sets: rho {Dd['mobi']['rho']:.2f}.", "",
        "**Known weaknesses.** Predictions are pulled towards the middle (low scores of patients come out too "
        "high); one dataset, Kinect; the drivers (SHAP) are elbow features more than the clinical ones.", "",
        f"**Licences of the data.** {LICENCES['kimore']}.", ""])

    E = res["e"]
    e9 = json.loads((D.ARTIFACTS / "confidence_advanced" / "final.json").read_text(encoding="utf-8"))
    sa, sc_ = E["sessions"]["chosen"], E["sessions"]["app"]
    from .test import rate
    card("model_e_confidence", "model E, movement confidence", [
        "**Purpose.** For every finished rep: how much it looks like a normal, good rep of the planned exercise "
        "(0-1), for the abnormal-movement alert (at least half of a session's reps at 0.2 or less).", "",
        f"**model_version:** chosen `confidence-phase9` ({e9['step']}: model A's 1D-CNN embedding + phase 5's "
        "detector, each divided by its median, added); NOT exported yet: the app runs `confidence-1.0` (phase 5, "
        "Mahalanobis + residual on the summaries, bundle models-2026-11-13).", "",
        "**Inputs.** The rep's 184 summaries + duration (the detector), and the rep's 32 frame channels resampled to "
        "64 frames (model A's 1D-CNN), with the planned exercise.", "",
        "**Output.** Confidence 0-1 (share of held-out normal reps that look less normal, stretched so that "
        f"{e9['mapping']['at']:.0%} of normal reps are at 0.2 or less).", "",
        "**Training data.** Normal reps only: verified correct reps of the training people + KIMORE's "
        "healthy-expert squats; model A's 1D-CNN on the training people's labelled reps.", "",
        "**Testing.** 5 person-grouped folds; the test people once.", "",
        "**Results (test people), ROC-AUC per exercise:**", "", md_table(E["per"]), "",
        f"Sessions: false alarms {rate(sa['normal'])} (app {rate(sc_['normal'])}); another exercise "
        f"{rate(sa['other'])}; tracking failures {rate(sa['failure'])}; MobiPhysio abduction {rate(sa['mobiphysio'])}.",
        "",
        "**Known weaknesses.** \"Normal\" is learnt from mostly healthy lab people; patients and phones look less "
        "normal. Knee extension and sit-to-stand have few normal reps. A prompt for the therapist to look, never a "
        "diagnosis.", "",
        f"**Licences of the data.** {licences(q.dataset)}.", ""])
