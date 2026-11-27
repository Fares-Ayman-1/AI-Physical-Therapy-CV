"""The final models as saved by their phases, and their predictions on new rows. Nothing here trains or changes
a model: every function loads a saved file and predicts.

  A   phase 2's LightGBM (shared + shoulder-flexion model), phase 4's sigmoid calibration and thresholds
      (the model the app runs: bundle models-2026-11-13)
  B   phase 6's choice B-5a: the phase 3 LightGBM on the centred 2-second window and the phase 6 ST-GCN with
      pre-training on the centred joint window, probabilities averaged, temperature from phase 6; also the
      app's model (phase 3 LightGBM, phase 4 temperature)
  C1  phase 8's logistic regression, one per KERAAL exercise
  D   phase 7's LightGBM on the set features
  E   phase 9's choice E-4b (model A's 1D-CNN space + phase 5's detector) and the app's model (phase 5, E-1b)

The test people's sequences are made here from the pipeline's files, without touching the training caches
(those caches keep only the rows they were last asked for).
"""
from __future__ import annotations

import __main__
import json
import pickle
from collections import defaultdict

import joblib
import numpy as np
import pandas as pd
import torch

from models.common import calibrate as K
from models.common import data as D
from models.deep import augment as A
from models.deep import joints as JT
from models.deep import nets
from models.deep import sequences as SQ
from models.deep import train as TR

ART = D.ARTIFACTS


# ---------------------------------------------------------------- data without the caches
def frame_sequences(rec_ids: set[str], datasets) -> dict[str, np.ndarray]:
    """{rec_id: [T, 32]} (models/deep/sequences.py) straight from the pipeline's frame features."""
    names = SQ.feature_names()
    out = {}
    for ds in sorted(set(datasets)):
        with open(SQ.FEATURES / ds / "frames.pkl", "rb") as f:
            for item in pickle.load(f):
                if item["rec_id"] in rec_ids:
                    out[item["rec_id"]] = SQ.prepare(np.asarray(item["features"]), names)
    missing = rec_ids - set(out)
    if missing:
        raise ValueError(f"{len(missing)} reps without frame features, e.g. {sorted(missing)[:3]}")
    return out


def joint_sequences(rec_ids: set[str], datasets) -> dict[str, np.ndarray]:
    """{rec_id: [T, 65]} (models/deep/joints.py) straight from data/interim/4_reps."""
    from data_pipeline.recording import load_dataset
    out = {}
    for ds in sorted(set(datasets)):
        for r in load_dataset(ds, "4_reps"):
            if r.rec_id in rec_ids:
                out[r.rec_id] = JT.prepare(r.joints)
    missing = rec_ids - set(out)
    if missing:
        raise ValueError(f"{len(missing)} reps not found in 4_reps, e.g. {sorted(missing)[:3]}")
    return out


def centre_windows(rec_ids: set[str], datasets) -> pd.DataFrame:
    """The centred 2-second window of every rep with its 184 summaries (models/recognition/windows.py)."""
    from data_pipeline.features import summarize
    from models.recognition import windows as W
    names = W.feature_names()
    t = np.arange(W.WINDOW, dtype=np.float64) / W.FPS
    rows = []
    for ds in sorted(set(datasets)):
        with open(W.FEATURES / ds / "frames.pkl", "rb") as f:
            for item in pickle.load(f):
                if item["rec_id"] not in rec_ids:
                    continue
                feats = np.asarray(item["features"], dtype=np.float64)
                kind, s = W.starts(len(feats), item["rec_id"])[0]
                rows.append({"rec_id": item["rec_id"], "window": kind, "window_start": s,
                             **summarize(names, W.cut(feats, s), t)})
    return pd.DataFrame(rows)


def broken_reps(table: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Phase 5's tracking failures of the given reps: their summaries and their frame sequences ("rec|kind")."""
    from data_pipeline.features import reference_lengths
    from data_pipeline.recording import load_dataset

    from models.confidence import failures as F
    need = set(table.rec_id)
    rows, seqs = [], {}
    for ds in sorted(table.dataset.unique()):
        recs = load_dataset(ds, "4_reps")
        by_set_view = defaultdict(list)
        for r in recs:
            by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))].append(r)
        for r in recs:
            if r.rec_id in need:
                ref = reference_lengths(by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))])
                rows.extend(F.summaries_of(r, ref))
                seqs.update(F.sequences_of(r, ref))
    return pd.DataFrame(rows), seqs


# ---------------------------------------------------------------- A
def load_a():
    a = joblib.load(ART / "quality_classic" / "model_a_classic.joblib")
    cal = joblib.load(ART / "quality_deep" / "calibration.joblib")
    return a, cal


def predict_a(a, cal, rows: pd.DataFrame) -> pd.DataFrame:
    cols = a["cols"]
    p = a["shared"].predict_proba(rows[cols])[:, 1]
    for fam, pipe in a["per_exercise"].items():
        m = (rows.family == fam).to_numpy()
        if m.any():
            p[m] = pipe.predict_proba(rows.loc[m, cols])[:, 1]
    pc = cal["calibrator"](p)
    th = rows.family.map(cal["thresholds"]).fillna(cal["thresholds"]["other"]).to_numpy()
    return pd.DataFrame({"p_raw": p, "p": pc, "threshold": th, "incorrect_pred": (pc >= th).astype(int)},
                        index=rows.index)


# ---------------------------------------------------------------- B
B_CLASSES = list(D.FAMILIES)


def load_b():
    from models.recognition import advanced as RA
    from models.recognition import classic as RC
    __main__.WindowModel = RC.WindowModel            # saved by `python -m models.recognition.classic`
    b2 = joblib.load(ART / "recognition" / "model_b_classic.joblib")
    b6 = torch.load(ART / "recognition_advanced" / "model_phase6.pt", weights_only=False)
    t4 = float(json.loads((ART / "recognition_deep" / "final.json").read_text(encoding="utf-8"))["temperature"])
    if list(b2["classes"]) != B_CLASSES:
        raise ValueError("model B's classes changed")
    return {"b2": b2, "b6": b6, "setup": RA.SETUP, "t_app": t4, "t_chosen": float(b6["calibration"]["temperature"])}


def predict_b(b, rows: pd.DataFrame) -> dict[str, np.ndarray]:
    """Probabilities [n, 7] of the parts, the chosen ensemble (calibrated) and the app's model (calibrated)."""
    ids = set(rows.rec_id)
    w = centre_windows(ids, rows.dataset).set_index("rec_id").loc[rows.rec_id.to_numpy()].reset_index()
    p2 = b["b2"]["model"].predict_proba(w)
    seqs = joint_sequences(ids, rows.dataset)
    dev = TR.device()
    prep = TR.Prepared(b["setup"], seqs, rows, dev)
    batch = prep.batch(rows)
    p6 = []
    for state in b["b6"]["states"]:
        model = nets.build("stgcn", JT.N_CHANNELS, len(B_CLASSES), 0, b["b6"]["params"]).to(dev)
        model.load_state_dict(state)
        p6.append(TR.predict(model, prep, batch))
    p6 = np.mean(p6, axis=0)
    ens = (p2 + p6) / 2
    return {"b2": p2, "b4c": p6, "chosen": K.apply_temperature(ens, b["t_chosen"]),
            "app": K.apply_temperature(p2, b["t_app"])}


# ---------------------------------------------------------------- C1
def load_c1():
    return joblib.load(ART / "mistakes" / "model_c1.joblib")


def predict_c1(c, rows: pd.DataFrame, classes) -> np.ndarray:
    from models.mistakes import lopo as L
    out = np.zeros((len(rows), len(classes)))
    for ex in rows.exercise.unique():
        sel = (rows.exercise == ex).to_numpy()
        m = c["models"][ex]
        out[sel] = L.aligned_proba(m, rows.loc[sel, c["cols"]], classes, m.classes_)
    return out


# ---------------------------------------------------------------- D
def load_d():
    return joblib.load(ART / "clinical" / "model_d.joblib")


def predict_d(d, sets: pd.DataFrame) -> np.ndarray:
    if d["kind"] != "lgbm":
        raise ValueError(f"model D's kind {d['kind']} is not handled here")
    return d["model"].predict(sets[d["cols"]])


# ---------------------------------------------------------------- E
def load_e():
    from models.confidence import advanced as AD
    __main__.SummaryScorer = AD.SummaryScorer         # saved by `python -m models.confidence.advanced`
    e5 = joblib.load(ART / "confidence" / "model_e.joblib")
    e9 = joblib.load(ART / "confidence_advanced" / "model_e_advanced.joblib")
    return e5, e9


class FixedPrepared(TR.Prepared):
    """TR.Prepared with the saved scaler of the final model (instead of fitting one)."""

    def __init__(self, setup, seqs, scaler, dev):
        self.setup, self.seqs, self.dev = setup, seqs, dev
        self.n_channels, self.scaler = SQ.N_CHANNELS, scaler
        mean = np.concatenate([scaler.mean, np.zeros(8)]).astype(np.float32)
        std = np.concatenate([scaler.std, np.ones(8)]).astype(np.float32)
        self.stats = (torch.tensor(mean, device=dev), torch.tensor(std, device=dev))


@torch.no_grad()
def embed(e9, seqs: dict, rows: pd.DataFrame, chunk: int = 1024) -> np.ndarray:
    """Model A's 1D-CNN body (average + maximum over time), as phase 9's Embedder."""
    from models.confidence import sequence as SE
    from models.quality.deep import SETUP as A_SETUP
    dev = TR.device()
    prep = FixedPrepared(A_SETUP, seqs, e9["embedding"]["scaler"], dev)
    models = []
    for state in e9["embedding"]["states"]:
        m = nets.build("tcn", SQ.N_CHANNELS, 1, A_SETUP.n_extra, SE.A_PARAMS).to(dev)
        m.load_state_dict(state)
        models.append(m.eval())
    out = []
    rows = rows.assign(incorrect=0.0)
    for i in range(0, len(rows), chunk):
        sub = rows.iloc[i:i + chunk]
        b = prep.batch(sub, np.ones(len(sub)))
        x, _ = A.sample(b.x, b.lengths, "whole", False, A_SETUP.aug)
        parts = []
        for m in models:
            h = m.body(x)
            parts.append(torch.cat([h.mean(dim=2), h.amax(dim=2)], dim=1).cpu().numpy())
        out.append(np.mean(parts, axis=0))
    return np.concatenate(out).astype(np.float64)


def scores_e(e5, e9, rows: pd.DataFrame, fam: str, Z: np.ndarray) -> dict[str, np.ndarray]:
    """Unusualness scores of rows for the planned exercise `fam`: the app's E-1b (phase 5) and the chosen E-4b.
    Z = the rows' embeddings (same order)."""
    X = rows[e5["cols"]].to_numpy(dtype=np.float64)
    app = e5["detectors"][fam].score(X)
    s1 = e9["e1b"].score(rows, fam) / e9["e1b"].med[fam]
    s4 = e9["embedding"]["detectors"][fam].score(Z) / e9["embedding"]["median"][fam]
    return {"app": app, "chosen": s1 + s4}


def confidence_e(e5, e9, fam: str, scores: dict) -> dict[str, np.ndarray]:
    from models.confidence import detectors as DT
    m5, m9 = e5["mapping"], e9["mapping"]
    return {"app": DT.stretch(DT.confidence(scores["app"], e5["held_out_normal"][fam]), m5["at"], m5["to"]),
            "chosen": DT.stretch(DT.confidence(scores["chosen"], e9["held_out_normal"][fam]), m9["at"], m9["to"])}
