"""Phase 11, part 1 (EXPORT): the newer chosen models B-5a (phase 6) and E-4b (phase 9) as ONNX files the browser can
run, in a new bundle next to model A (unchanged).

    python -m models.export.advanced                    # build, check against Python, time
    python -m models.export.advanced --web <folder>     # also run them with onnxruntime-web (Node, WebAssembly)

Builds models/artifacts/bundle/models-2026-11-28/ (not in git; the web app copies it to frontend/public/models/):
  quality/       model A as in models-2026-11-13 (quality-1.0, copied)
  recognition/   trees.onnx   phase 3 LightGBM on the 184 summaries of the centred 2-second window (as before)
                 stgcn.onnx   phase 6 ST-GCN with pre-training (3 seeds) on the same window's 65 joint channels; it
                              also takes the trees' probabilities, averages the two models and applies phase 6's
                              temperature (B-5a)
  confidence/    model.onnx   E-4b: model A's 1D-CNN body on the rep resampled to 64 frames (32 channels), the
                              Mahalanobis + residual detector on its embedding and phase 5's detector on the rep's
                              summaries, each divided by its median, added; then the confidence mapping
  */model.json, */examples.json, manifest.json

The windows and the resampling are done by the app (the graphs take fixed-size inputs, as the guide asks):
  joint window   the rep's frames at positions floor((n - 60) / 2) + 0..59, clamped to the first and last frame
  trees window   models/recognition/windows.py: the centred 60 frames; a shorter rep padded with (60 - n) // 2
                 copies of its first frame before and the rest after (a different split than the joint window)
  64 frames      a rep longer than 256 frames is first resampled to 256 (linear, float32), then the 64 positions
                 linspace(0, 1, 64) x (n - 1), linear interpolation (models/deep/augment.py, "whole")
Every output is checked against the Python models of phase 10 (models/final/load.py, run on the CPU in float32)
on training people's reps; the test people are not used. Writes models/reports/phase11_export.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import pandas as pd
import torch
from torch import nn

from models.common import data as D
from models.common.report import md_table, write
from models.deep import joints as JT
from models.deep import nets
from models.deep import sequences as SQ
from models.final import load as LD

VERSION = "models-2026-11-28"
OLD = D.ARTIFACTS / "bundle" / "models-2026-11-13"
OUT = D.ARTIFACTS / "bundle" / VERSION
WEB_CHECK = Path(__file__).with_name("web_check_multi.mjs")
WINDOW = 60
OUT_A = 64
EPS = 1e-6
N_CHECK = 600
N_EXAMPLES = 20
TOL_P = 1e-4                       # networks in float32: probabilities within this
APP = list(D.APP_EXERCISES)


# ---------------------------------------------------------------- inputs as the app makes them
def joint_window(seq: np.ndarray) -> np.ndarray:
    """[T, 65] -> [65, 60]: positions floor((n - 60) / 2) + k, clamped (models/deep/augment.py, "windows")."""
    n = len(seq)
    start = (n - WINDOW) // 2
    idx = np.clip(np.arange(WINDOW) + start, 0, n - 1)
    return np.ascontiguousarray(seq[idx].T, dtype=np.float32)


def resample64(seq: np.ndarray) -> np.ndarray:
    """[T, 32] -> [32, 64] (float32), as sequences.pack("whole") + augment.sample(train=False)."""
    x = SQ.shorten(np.asarray(seq, dtype=np.float32), "whole")
    n = len(x)
    pos = torch.linspace(0, 1, OUT_A)[None, :] * torch.tensor([float(n - 1)])[:, None]
    from models.deep import augment as A
    t = torch.tensor(x.T[None], dtype=torch.float32)
    return A.gather(t, torch.tensor([n]), pos)[0].numpy()


# ---------------------------------------------------------------- B-5a
class RecognitionHead(nn.Module):
    """joints [N, 65, 60] + the trees' probabilities [N, 7] -> the averaged and temperature-scaled probabilities."""

    def __init__(self, b6: dict, n_classes: int):
        super().__init__()
        self.nets = nn.ModuleList()
        for state in b6["states"]:
            m = nets.build("stgcn", JT.N_CHANNELS, n_classes, 0, b6["params"])
            m.load_state_dict(state)
            self.nets.append(m.eval())
        self.t = float(b6["calibration"]["temperature"])

    def forward(self, joints, p_trees):
        p = torch.stack([torch.softmax(m(joints), dim=1) for m in self.nets]).mean(0)
        ens = (p + p_trees) / 2
        z = torch.log(torch.clamp(ens, EPS, 1.0)) / self.t
        return ens, torch.softmax(z, dim=1)


# ---------------------------------------------------------------- E-4b
def _mahalanobis_params(det) -> dict:
    return {k: torch.tensor(np.asarray(v, dtype=np.float64)) for k, v in
            (("fill", det.fill), ("mean", det.mean), ("sd", det.sd), ("components", det.components),
             ("location", det.location), ("precision", det.precision))} | {
        "t2": float(det.t2_scale), "q": float(det.q_scale), "residual": bool(det.residual)}


class Mahalanobis(nn.Module):
    def __init__(self, det):
        super().__init__()
        p = _mahalanobis_params(det)
        for k in ("fill", "mean", "sd", "components", "location", "precision"):
            self.register_buffer(k, p[k])
        self.t2, self.q, self.residual = p["t2"], p["q"], p["residual"]

    def forward(self, x):                                       # float64 [N, d]
        z = (torch.where(torch.isnan(x), self.fill, x) - self.mean) / self.sd
        y = z @ self.components.T
        d = y - self.location
        t2 = ((d @ self.precision) * d).sum(dim=1)
        if not self.residual:
            return t2
        r = z - y @ self.components
        return t2 / self.t2 + (r * r).sum(dim=1) / self.q


class ConfidenceModel(nn.Module):
    """x [N, 196] (model A's input vector, float64) + seq [N, 32, 64] (float32, not scaled) -> score, confidence."""

    def __init__(self, e9: dict, names_a: list[str], cols_e1b: list[str]):
        super().__init__()
        from models.confidence import sequence as SE
        from models.quality.deep import SETUP as A_SETUP
        emb = e9["embedding"]
        sc = emb["scaler"]
        self.register_buffer("seq_mean", torch.tensor(sc.mean, dtype=torch.float32)[None, :, None])
        self.register_buffer("seq_std", torch.tensor(sc.std, dtype=torch.float32)[None, :, None])
        self.bodies = nn.ModuleList()
        for state in emb["states"]:
            m = nets.build("tcn", SQ.N_CHANNELS, 1, A_SETUP.n_extra, SE.A_PARAMS)
            m.load_state_dict(state)
            self.bodies.append(m.body.eval())
        self.register_buffer("cols", torch.tensor([names_a.index(c) for c in cols_e1b]))
        self.register_buffer("onehot", torch.tensor([names_a.index(f"family_{f}") for f in APP]))
        self.e1b = nn.ModuleList([Mahalanobis(e9["e1b"].dets[f]) for f in APP])
        self.emb = nn.ModuleList([Mahalanobis(emb["detectors"][f]) for f in APP])
        self.med1 = [float(e9["e1b"].med[f]) for f in APP]
        self.med4 = [float(emb["median"][f]) for f in APP]
        for i, f in enumerate(APP):
            self.register_buffer(f"held_{i}", torch.tensor(np.sort(e9["held_out_normal"][f]), dtype=torch.float64))
        self.at, self.to = float(e9["mapping"]["at"]), float(e9["mapping"]["to"])

    def embed(self, seq):
        v = (seq[:, :24] - self.seq_mean) / self.seq_std
        v = torch.where(torch.isnan(v), torch.zeros_like(v), v)
        x = torch.cat([v, seq[:, 24:]], dim=1)
        parts = []
        for body in self.bodies:
            h = body(x)
            parts.append(torch.cat([h.mean(dim=2), h.amax(dim=2)], dim=1))
        return torch.stack(parts).mean(0).double()

    def forward(self, x, seq):
        z = self.embed(seq)
        xs = x[:, self.cols]
        scores, confs = [], []
        for i in range(len(APP)):
            s = self.e1b[i](xs) / self.med1[i] + self.emb[i](z) / self.med4[i]
            held = getattr(self, f"held_{i}")
            c = (held[None, :] > s[:, None]).double().mean(dim=1)
            c = torch.where(c <= self.at, c / self.at * self.to,
                            self.to + (c - self.at) / (1 - self.at) * (1 - self.to))
            scores.append(s)
            confs.append(c)
        pick = x[:, self.onehot]
        return (torch.stack(scores, 1) * pick).sum(1), (torch.stack(confs, 1) * pick).sum(1)


# ---------------------------------------------------------------- export and checks
def to_onnx(module: nn.Module, args: tuple, names_in: list[str], names_out: list[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(module, args, str(path), input_names=names_in, output_names=names_out, opset_version=17,
                      dynamic_axes={n: {0: "N"} for n in names_in + names_out}, dynamo=False)
    onnx.checker.check_model(onnx.load(str(path)))


def sess(path: Path) -> ort.InferenceSession:
    o = ort.SessionOptions()
    o.intra_op_num_threads = o.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), o, providers=["CPUExecutionProvider"])


def timing(s: ort.InferenceSession, feeds_one: dict, runs: int = 200) -> dict:
    for _ in range(10):
        s.run(None, feeds_one)
    t = []
    for _ in range(runs):
        a = time.perf_counter()
        s.run(None, feeds_one)
        t.append((time.perf_counter() - a) * 1000)
    return {"median_ms": float(np.median(t)), "p95_ms": float(np.percentile(t, 95))}


def check_rows(seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Training people's reps (the test people stay untouched): B's rows and E's rows (normal reps of the app
    exercises and other exercises, each scored for its own exercise or for a random app exercise)."""
    r = D.recognition_table()
    rb = r[(r.split == "train") & r.measured & ~r.lookalike].sample(N_CHECK, random_state=seed).reset_index(drop=True)
    q = D.quality_table()
    qe = q[(q.split == "train") & q.measured & q.family.isin(APP)].sample(N_CHECK, random_state=seed)
    return rb, qe.reset_index(drop=True)


def build_b(rb: pd.DataFrame) -> dict:
    b = LD.load_b()
    ref = LD.predict_b(b, rb)                                   # the Python models (phase 10)
    trees = sess(OLD / "recognition" / "model.onnx")
    w = LD.centre_windows(set(rb.rec_id), rb.dataset).set_index("rec_id").loc[rb.rec_id.to_numpy()]
    X = w[b["b2"]["inputs"]].to_numpy(dtype=np.float64)
    p_trees = trees.run(["probabilities"], {"x": X})[0]
    seqs = LD.joint_sequences(set(rb.rec_id), rb.dataset)
    Jw = np.stack([joint_window(seqs[r]) for r in rb.rec_id])
    head = RecognitionHead(b["b6"], len(LD.B_CLASSES)).eval()
    path = OUT / "recognition" / "stgcn.onnx"
    to_onnx(head, (torch.tensor(Jw[:2]), torch.tensor(p_trees[:2], dtype=torch.float32)), ["joints", "p_trees"],
            ["probabilities", "probabilities_calibrated"], path)
    s = sess(path)
    got = s.run(None, {"joints": Jw, "p_trees": p_trees.astype(np.float32)})
    diff_p = float(np.abs(got[1] - ref["chosen"]).max())
    changed = int((got[1].argmax(1) != ref["chosen"].argmax(1)).sum())
    shutil.copy(OLD / "recognition" / "model.onnx", OUT / "recognition" / "trees.onnx")
    feeds = {"joints": Jw[:1], "p_trees": p_trees[:1].astype(np.float32)}
    tim_st = timing(s, feeds)
    tim_tr = timing(trees, {"x": X[:1]})
    ex = {"inputs": {"trees": {"x": nan_list(X[:N_EXAMPLES])},
                     "stgcn": {"joints": Jw[:N_EXAMPLES].tolist(),
                               "p_trees": p_trees[:N_EXAMPLES].astype(np.float32).tolist()}},
          "outputs": {"probabilities_calibrated": got[1][:N_EXAMPLES].tolist()}}
    (OUT / "recognition" / "examples.json").write_text(json.dumps(ex), encoding="utf-8")
    return {"rows": len(rb), "max_diff": diff_p, "top_class_changed": changed, "ok": diff_p <= TOL_P,
            "trees": tim_tr, "stgcn": tim_st,
            "bytes": {"trees.onnx": (OUT / "recognition" / "trees.onnx").stat().st_size,
                      "stgcn.onnx": path.stat().st_size},
            "temperature": b["b6"]["calibration"]["temperature"]}


def nan_list(a: np.ndarray) -> list:
    """Any-dimensional array -> nested lists with None for NaN (JSON has no NaN)."""
    a = np.asarray(a, dtype=np.float64)
    return np.where(np.isfinite(a), a, None).tolist()


def build_e(qe: pd.DataFrame) -> dict:
    e5, e9 = LD.load_e()
    a, _ = LD.load_a()
    names_a = list(a["shared"].named_steps["prep"].get_feature_names_out())
    rng = np.random.default_rng(1)
    planned = np.where(rng.random(len(qe)) < 0.7, qe.family.to_numpy(), rng.choice(APP, len(qe)))
    rows = qe.assign(family=planned, cam=[D.APP_VIEW[f] for f in planned])
    X = a["shared"].named_steps["prep"].transform(rows[a["cols"]]).astype(np.float64)
    seqs = LD.frame_sequences(set(qe.rec_id), qe.dataset)
    S64 = np.stack([resample64(seqs[r]) for r in qe.rec_id])
    ref_s, ref_c = np.zeros(len(qe)), np.zeros(len(qe))
    for fam in APP:
        sel = (planned == fam)
        if not sel.any():
            continue
        sub = qe[sel]
        Z = LD.embed(e9, seqs, sub.assign(family=fam))
        sc = LD.scores_e(e5, e9, sub, fam, Z)
        ref_s[sel], ref_c[sel] = sc["chosen"], LD.confidence_e(e5, e9, fam, sc)["chosen"]
    model = ConfidenceModel(e9, names_a, e9["e1b"].cols).eval()
    path = OUT / "confidence" / "model.onnx"
    to_onnx(model, (torch.tensor(X[:2]), torch.tensor(S64[:2])), ["x", "seq"], ["score", "confidence"], path)
    s = sess(path)
    got_s, got_c = s.run(None, {"x": X, "seq": S64})
    held_n = {f: len(e9["held_out_normal"][f]) for f in APP}
    ex = {"inputs": {"x": nan_list(X[:N_EXAMPLES]), "seq": nan_list(S64[:N_EXAMPLES])},
          "outputs": {"score": got_s[:N_EXAMPLES].tolist(), "confidence": got_c[:N_EXAMPLES].tolist()}}
    (OUT / "confidence" / "examples.json").write_text(json.dumps(ex), encoding="utf-8")
    rel = np.abs(got_s - ref_s) / np.maximum(1, np.abs(ref_s))
    return {"rows": len(qe), "score_max_rel_diff": float(rel.max()),
            "confidence_max_diff": float(np.abs(got_c - ref_c).max()),
            "confidence_changed_reps": int((np.abs(got_c - ref_c) > 1e-9).sum()),
            "alert_decisions_changed": int(((got_c <= 0.2) != (ref_c <= 0.2)).sum()),
            "one_step": 1 / min(held_n.values()), "ok": float(rel.max()) <= 1e-4,
            "time": timing(s, {"x": X[:1], "seq": S64[:1]}), "bytes": path.stat().st_size,
            "names_a": names_a, "e9": e9}


def specs(b_res: dict, e_res: dict) -> dict:
    today = dt.date.today().isoformat()
    old_q = json.loads((OLD / "quality" / "model.json").read_text(encoding="utf-8"))
    old_r = json.loads((OLD / "recognition" / "model.json").read_text(encoding="utf-8"))
    e9 = e_res["e9"]
    rec = {"model_version": "recognition-2.0", "made": today, "step": "B-5a (phase 6): phase 3 LightGBM + phase 6 "
           "ST-GCN with pre-training, probabilities averaged, temperature scaling",
           "files": {"trees.onnx": {"inputs": old_r["inputs"] | {"window": "the centred 60 frames of the rep; a "
                                                                            "shorter rep padded with (60 - n) // 2 "
                                                                            "copies of its first frame before and the "
                                                                            "rest of its last frame after"},
                                    "outputs": {"probabilities": "use this one (raw softmax, input of stgcn.onnx)"}},
                     "stgcn.onnx": {"inputs": {"joints": {"dtype": "float32", "shape": ["N", 65, 60],
                                                          "how": "the rep's cleaned joints (torso units, y up, 30 "
                                                                 "fps) as 65 channels (models/deep/joints.py: x, y, "
                                                                 "speeds / 3, not-seen mask; channel = kind x 13 + "
                                                                 "joint), at frames floor((n - 60) / 2) + 0..59 "
                                                                 "clamped to the first and last frame"},
                                               "p_trees": {"dtype": "float32", "shape": ["N", 7],
                                                           "how": "trees.onnx's probabilities for the same rep"}},
                                    "outputs": {
                                        "probabilities": "the average of the two models",
                                        "probabilities_calibrated": "after temperature scaling: use this one"}}},
           "classes": list(LD.B_CLASSES), "temperature": b_res["temperature"],
           "app_use": "once per finished rep, stored for the therapist only (phase 11 decision); no warning to the "
                      "patient",
           "external_check": "phase 10: 65.7 % of MobiPhysio's phone abduction reps recognised (aim 85 %)",
           "trained_on": old_r["trained_on"]}
    conf = {"model_version": "confidence-2.0", "made": today, "step": e9["step"],
            "inputs": {"x": old_q["inputs"] | {"same_as": "quality"},
                       "seq": {"dtype": "float32", "shape": ["N", 32, 64],
                               "how": "the rep's 32 frame channels (models/deep/sequences.py: 8 angles with "
                                      "unreliable values filled in time, 8 trunk channels, 8 angle speeds, 8 "
                                      "not-reliable masks), NOT scaled (the graph scales them); a rep longer than "
                                      "256 frames resampled to 256 first, then to 64 frames by linear "
                                      "interpolation at linspace(0, 1, 64) x (n - 1)"}},
            "outputs": {"score": "how unusual the rep is for the planned exercise (higher = less normal)",
                        "confidence": "0-1: how normal the rep looks; 0 when the planned exercise has no detector"},
            "exercises": APP, "mapping": e9["mapping"],
            "alert": {"abnormal_movement": "stays OFF (phase 11 decision): in phase 10 it fired on 44 % of "
                                           "MobiPhysio's phone sessions"},
            "app_use": "once per finished rep, stored for the therapist only"}
    return {"recognition": rec, "confidence": conf}


def web_check(node_modules: str) -> dict:
    out = subprocess.run(["node", str(WEB_CHECK), str(OUT), node_modules], capture_output=True, text=True, timeout=900)
    if out.returncode:
        raise RuntimeError(f"web check failed:\n{out.stdout}\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def report(b_res, e_res, web, seconds) -> None:
    sizes = pd.DataFrame([{"file": f"recognition/{k}", "MB": round(v / 1e6, 2)} for k, v in b_res["bytes"].items()]
                         + [{"file": "confidence/model.onnx", "MB": round(e_res["bytes"] / 1e6, 2)}])
    rows = [{"model": "B-5a (recognition-2.0)", "reps checked": b_res["rows"],
             "largest difference": f"{b_res['max_diff']:.1e} (probabilities)",
             "decisions changed": f"{b_res['top_class_changed']} top classes",
             "time per rep (onnxruntime, 1 thread)": f"trees {b_res['trees']['median_ms']:.2f} ms + ST-GCN "
                                                     f"{b_res['stgcn']['median_ms']:.2f} ms"},
            {"model": "E-4b (confidence-2.0)", "reps checked": e_res["rows"],
             "largest difference": f"{e_res['score_max_rel_diff']:.1e} (score, relative); confidence "
                                   f"{e_res['confidence_max_diff']:.4f}",
             "decisions changed": f"{e_res['alert_decisions_changed']} alert decisions (confidence <= 0.2)",
             "time per rep (onnxruntime, 1 thread)": f"{e_res['time']['median_ms']:.2f} ms"}]
    md = ["# Phase 11, part 1 (EXPORT OF B-5a AND E-4b) report", "",
          f"Made by `python -m models.export.advanced` in {seconds:.0f} s. Bundle `{VERSION}` "
          "(`models/artifacts/bundle/`, not in git): model A unchanged (quality-1.0), model B = phase 6's B-5a "
          "(recognition-2.0), model E = phase 9's E-4b (confidence-2.0).", "",
          "Checked on training people's reps only (the test people are not used again): the ONNX files against the "
          "Python models of phase 10 (`models/final/load.py`), with the windows and the 64-frame resampling made as "
          "the app will make them.", "", md_table(pd.DataFrame(rows)), "", md_table(sizes), "",
          f"E's confidence moves in steps of 1 / (held-out normal reps), at most {e_res['one_step']:.4f} here; a "
          "float32 difference in the network can move a rep across one step, which is why the confidence can differ "
          "slightly while the score agrees to float precision.", ""]
    if web:
        md += ["## onnxruntime-web (WebAssembly, Node)", "",
               md_table(pd.DataFrame([{"file": k} | v for k, v in web["models"].items()])), "",
               f"onnxruntime-web {web['version']}, Node {web['node']}.", ""]
    md += ["## How the app uses them (phase 11 decision)", "",
           "Both run once per finished rep and are stored for the therapist only: the recognised exercise and its "
           "probability, and the movement confidence. The patient sees no warning, and the abnormal-movement alert "
           "stays off (phase 10: B recognised 65.7 % of MobiPhysio's phone abduction reps; E's alert fired on 44 % "
           "of MobiPhysio sessions).", ""]
    write("phase11_export", md)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--web")
    args = ap.parse_args()
    # the Python answers on the CPU in full float32 (a GPU computes convolutions in TF32, about 1e-3 relative)
    from models.deep import train as TR
    TR.device = lambda: torch.device("cpu")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(OLD / "quality", OUT / "quality")
    rb, qe = check_rows()
    b_res = build_b(rb)
    print(f"B: {({k: v for k, v in b_res.items() if k != 'bytes'})}", flush=True)
    e_res = build_e(qe)
    print(f"E: {({k: v for k, v in e_res.items() if k not in ('names_a', 'e9')})}", flush=True)
    sp = specs(b_res, e_res)
    for name, spec in sp.items():
        (OUT / name / "model.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    files = {"quality": ["quality/model.onnx", "quality/model.json"],
             "recognition": ["recognition/trees.onnx", "recognition/stgcn.onnx", "recognition/model.json"],
             "confidence": ["confidence/model.onnx", "confidence/model.json"]}
    versions = {"quality": "quality-1.0", "recognition": "recognition-2.0", "confidence": "confidence-2.0"}
    manifest = {"bundle": VERSION, "made": dt.date.today().isoformat(),
                "models": {n: {"version": versions[n], "files": f,
                               "bytes": sum((OUT / p).stat().st_size for p in f if p.endswith(".onnx"))}
                           for n, f in files.items()},
                "runtime": "onnxruntime-web (WebAssembly); see each model.json for input types"}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    web = web_check(args.web) if args.web else None
    report(b_res, e_res, web, time.time() - t0)
    print(f"done in {time.time() - t0:.0f} s; bundle {OUT}")
    if not (b_res["ok"] and e_res["ok"]) or (web and not web.get("ok")):
        sys.exit("an exported model does not give Python's answers: see the report")


if __name__ == "__main__":
    main()
