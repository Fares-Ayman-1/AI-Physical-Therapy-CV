"""Phase 5, part 2 (EXPORT): the chosen models A, B and E as ONNX files the browser can run (guide 08).

    python -m models.export.bundle                       # build, check against Python, time
    python -m models.export.bundle --web <folder>        # also run the files with onnxruntime-web (Node, WebAssembly);
                                                         # <folder> = a node_modules folder holding onnxruntime-web

Builds models/artifacts/bundle/<VERSION>/ (not in git; phase 11 copies it to frontend/public/models/):
  manifest.json                 the bundle version and each model's version and files
  quality/      model.onnx      model A: phase 2 LightGBM (+ shoulder-flexion model) + phase 4 calibration
  recognition/  model.onnx      model B: phase 3 LightGBM + phase 4 temperature
  confidence/   model.onnx      model E: phase 5 detectors + confidence mapping
  */model.json                  what the app needs to use the model exactly as trained (inputs in order, outputs,
                                thresholds, calibration, confidence table, training data, licence)
  */examples.json               20 rows: inputs and the outputs Python gives (for the app's tests in phase 11)

Every output is checked against the Python model on every row of the training people (the test people are not
touched): the trees must give LightGBM's numbers (64-bit, so the difference is float rounding only), model E's
confidence must be identical. Time per rep is measured with onnxruntime on one CPU thread, one rep at a time.
Writes models/reports/phase5_export.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import onnx
import onnxruntime as ort
import pandas as pd

import __main__
from models.common import calibrate as K
from models.common import data as D
from models.common.report import md_table, write
from models.confidence import detectors as DT

from . import graphs, trees

VERSION = "models-2026-11-13"
OUT = D.ARTIFACTS / "bundle" / VERSION
TOL = 1e-9                     # largest allowed difference from Python (float rounding only)
N_EXAMPLES = 20
TIMING_RUNS = 300
LICENCE = {"uiprmd": "PDDL 1.0", "irds": "CC BY 4.0", "execheck": "CC BY 4.0 (per the paper)",
           "kimore": "free for research, cite the paper", "keraal": "CC BY-NC-SA (non-commercial, share-alike)"}
WEB_CHECK = Path(__file__).with_name("web_check.mjs")


# ---------------------------------------------------------------- loading the chosen models
def load_quality():
    a = joblib.load(D.ARTIFACTS / "quality_classic" / "model_a_classic.joblib")
    cal = joblib.load(D.ARTIFACTS / "quality_deep" / "calibration.joblib")
    deep = json.loads((D.ARTIFACTS / "quality_deep" / "final.json").read_text(encoding="utf-8"))
    if deep.get("in_ensemble"):
        raise ValueError("phase 4 chose an ensemble with the deep model: its export is not written")
    if cal["calibrator"].method != "sigmoid":
        raise ValueError("only the sigmoid calibration is exported")
    return a, cal


def load_recognition():
    from models.recognition import classic as RC
    __main__.WindowModel = RC.WindowModel          # the file was saved by `python -m models.recognition.classic`
    b = joblib.load(D.ARTIFACTS / "recognition" / "model_b_classic.joblib")
    deep = json.loads((D.ARTIFACTS / "recognition_deep" / "final.json").read_text(encoding="utf-8"))
    if deep.get("in_ensemble"):
        raise ValueError("phase 4 chose an ensemble with the deep model: its export is not written")
    if b["model"].seen != list(b["classes"]):
        raise ValueError("the final model B did not see every class")
    return b, float(deep["temperature"])


def booster(pipe):
    return pipe.named_steps["clf"].booster_


# ---------------------------------------------------------------- the rows and Python's answers
def quality_rows(a, cal) -> tuple[pd.DataFrame, np.ndarray, dict]:
    q = D.quality_table()
    q = q[q.split == "train"].reset_index(drop=True)
    cols = a["cols"]
    X = a["shared"].named_steps["prep"].transform(q[cols]).astype(np.float64)
    p = a["shared"].predict_proba(q[cols])[:, 1]
    for fam, pipe in a["per_exercise"].items():
        m = (q.family == fam).to_numpy()
        if not np.array_equal(pipe.named_steps["prep"].transform(q[cols]), X, equal_nan=True):
            raise AssertionError(f"the {fam} model prepares its inputs differently")
        p[m] = pipe.predict_proba(q.loc[m, cols])[:, 1]
    return q, X, {"p_incorrect": p, "p_incorrect_calibrated": cal["calibrator"](p)}


def recognition_rows(b, temperature) -> tuple[pd.DataFrame, np.ndarray, dict]:
    from models.recognition import windows as W
    r = D.recognition_table()
    r = r[(r.split == "train") & ~r.lookalike].reset_index(drop=True)
    w = W.load(r)
    w = w[w.window == "centre"].merge(r[["rec_id", "sample_id", "dataset", "subject", "family", "split"]],
                                      on="rec_id", how="inner", validate="one_to_one")
    X = w[b["inputs"]].to_numpy(dtype=np.float64)
    p = b["model"].predict_proba(w)
    return w, X, {"probabilities": p, "probabilities_calibrated": K.apply_temperature(p, temperature)}


def confidence_rows(e, a) -> tuple[pd.DataFrame, np.ndarray, dict]:
    q, r = D.quality_table(), D.recognition_table()
    rows = pd.concat([q[q.split == "train"], r[(r.split == "train") & ~r.sample_id.isin(set(q.sample_id))]],
                     ignore_index=True)
    rows = rows[rows.family.isin(D.APP_EXERCISES)].reset_index(drop=True)
    X = a["shared"].named_steps["prep"].transform(rows[a["cols"]]).astype(np.float64)
    score, conf = np.full(len(rows), np.nan), np.full(len(rows), np.nan)
    m = e["mapping"]
    for fam, det in e["detectors"].items():
        sel = (rows.family == fam).to_numpy()
        s = det.score(rows.loc[sel, e["cols"]].to_numpy(dtype=np.float64))
        score[sel] = s
        conf[sel] = DT.stretch(DT.confidence(s, e["held_out_normal"][fam]), m["at"], m["to"])
    return rows, X, {"score": score, "confidence": conf}


# ---------------------------------------------------------------- checks and timing
def session(model: onnx.ModelProto) -> ort.InferenceSession:
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1
    so.inter_op_num_threads = 1
    return ort.InferenceSession(model.SerializeToString(), so, providers=["CPUExecutionProvider"])


def compare(sess, X, ref: dict) -> tuple[dict, dict]:
    names = [o.name for o in sess.get_outputs()]
    got = dict(zip(names, sess.run(None, {"x": X}), strict=True))
    diffs = {}
    for k, v in ref.items():
        d = np.abs(np.asarray(got[k], dtype=np.float64) - v)
        if np.isnan(d).any():
            raise AssertionError(f"{k}: NaN where Python has a number (or the other way)")
        diffs[k] = float(d.max())
    return got, diffs


def timing(sess, X) -> dict:
    one = X[:1]
    for _ in range(20):
        sess.run(None, {"x": one})
    times = []
    for i in range(TIMING_RUNS):
        row = X[i % len(X): i % len(X) + 1]
        t0 = time.perf_counter()
        sess.run(None, {"x": row})
        times.append((time.perf_counter() - t0) * 1000)
    return {"median_ms": float(np.median(times)), "p95_ms": float(np.percentile(times, 95))}


# ---------------------------------------------------------------- the packages
def as_json_rows(X: np.ndarray) -> list[list]:
    return [[None if np.isnan(v) else float(v) for v in row] for row in X]


def example_rows(rows: pd.DataFrame, n: int = N_EXAMPLES) -> np.ndarray:
    """N_EXAMPLES rows spread over the families (and datasets), the same every run."""
    order = rows.assign(_i=np.arange(len(rows))).sort_values(["family", "dataset", "rec_id"])
    pick = [g._i.to_numpy()[np.linspace(0, len(g) - 1, 4).astype(int)] for _, g in order.groupby("family")]
    return np.concatenate(pick)[:n]


def trained_on(t: pd.DataFrame) -> dict:
    t = t[t.split == "train"]
    return {"datasets": sorted(t.dataset.unique()), "people": int(t.subject.nunique()),
            "licences": {ds: LICENCE[ds] for ds in sorted(t.dataset.unique())}}


def write_package(name: str, model: onnx.ModelProto, spec: dict, X: np.ndarray, got: dict, idx: np.ndarray) -> dict:
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    onnx.save(model, folder / "model.onnx")
    (folder / "model.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    ex = {"inputs": as_json_rows(X[idx]), "outputs": {k: np.asarray(v)[idx].tolist() for k, v in got.items()},
          "note": "null = a missing value (NaN); outputs are what onnxruntime and Python give for these inputs"}
    (folder / "examples.json").write_text(json.dumps(ex), encoding="utf-8")
    return {"file": f"{name}/model.onnx", "bytes": (folder / "model.onnx").stat().st_size}


def specs(a, cal, b, temperature, e, names_a, q, w_table) -> dict:
    today = dt.date.today().isoformat()
    families = list(D.FAMILIES)
    cams = sorted(set(D.CAMERA.values()))
    rep_inputs = {"dtype": "float64", "shape": ["N", len(names_a)], "names": names_a,
                  "how": "one finished rep: the 184 summaries of data_pipeline.features.summarize() over the rep "
                         "(real times), then n_frames and duration_s, then one-hot of the planned exercise "
                         f"(family_*, in the order {families}) and of the app's camera view for it (cam_*, "
                         f"{cams}); NaN = not measured (the models handle it)"}
    th = cal["thresholds"]
    quality = {
        "model_version": "quality-1.0", "made": today, "inputs": rep_inputs,
        "outputs": {"p_incorrect": "P(the rep is incorrect), as trained",
                    "p_incorrect_calibrated": "the same, calibrated (phase 4, sigmoid): use this one"},
        "decision": {"rule": "incorrect when p_incorrect_calibrated >= threshold of the planned exercise",
                     "thresholds": th},
        "app_use": "version 1: fills only the rep's quality = 100 x (1 - p_incorrect_calibrated); is_correct keeps "
                   "coming from the mistake codes (guide 08 §4 item 4)",
        "calibration": {"method": "sigmoid on logit(clip(p, 1e-6, 1 - 1e-6))", "built_into_graph": True,
                        "coef": float(cal["calibrator"].m.coef_[0, 0]),
                        "intercept": float(cal["calibrator"].m.intercept_[0])},
        "models": {"shared": "LightGBM", **{f: "own LightGBM, used when family_" + f + " = 1"
                                             for f in a["per_exercise"]}},
        "trained_on": trained_on(q) | {"label": "verified correct / incorrect reps (rep_labelled)"}}
    recognition = {
        "model_version": "recognition-1.0", "made": today,
        "inputs": {"dtype": "float64", "shape": ["N", len(b["inputs"])], "names": b["inputs"],
                   "how": f"the last {b['window']} frames (30 fps, 2 s; pad a shorter start with its first and last "
                          "frame) summarised with data_pipeline.features.summarize() and times 0, 1/30, ... s; "
                          "NaN = not measured"},
        "outputs": {"probabilities": f"one per class, in the order {list(b['classes'])}",
                    "probabilities_calibrated": "the same after temperature scaling (phase 4): use this one"},
        "classes": list(b["classes"]), "calibration": {"method": "temperature", "temperature": temperature,
                                                         "built_into_graph": True},
        "app_use": "every 0.5 s on the last 2 s; vote over 3 s (guide 08 §3)",
        "trained_on": trained_on(w_table) | {"label": "the exercise of every usable rep (look-alikes left out)"}}
    m = e["mapping"]
    conf_table = {f: np.percentile(e["held_out_normal"][f], np.arange(101)).tolist() for f in D.APP_EXERCISES}
    confidence = {
        "model_version": "confidence-1.0", "made": today, "inputs": rep_inputs | {"same_as": "quality"},
        "outputs": {"score": "how unusual the rep is for the planned exercise (higher = less normal)",
                    "confidence": "0-1: how normal the rep looks (0 = less normal than every held-out normal rep); "
                                  "0 when the planned exercise has no detector"},
        "exercises": list(D.APP_EXERCISES), "detector": e["step"],
        "mapping": {"how": f"share of held-out normal reps with a higher score, then stretched so that about "
                           f"{m['at']:.0%} of normal reps get <= {m['to']}", **m, "built_into_graph": True},
        "confidence_table": {"what": "101 percentiles of each exercise's held-out normal scores (for reading; the "
                                     "graph uses all of them)", "percentiles": conf_table},
        "alert": e["alert"] | {"rule": "abnormal_movement fires when >= min_share_of_reps of a session's reps have "
                                       "confidence <= max_model_confidence"},
        "trained_on": {"normal_rows_per_exercise": e["trained_on"],
                       "label": "verified correct reps + KIMORE healthy-expert squats, training people only"}}
    return {"quality": quality, "recognition": recognition, "confidence": confidence}


# ---------------------------------------------------------------- the web check (onnxruntime-web in Node)
def web_check(node_modules: str) -> dict:
    out = subprocess.run(["node", str(WEB_CHECK), str(OUT), node_modules], capture_output=True, text=True, timeout=900)
    if out.returncode:
        raise RuntimeError(f"web check failed:\n{out.stdout}\n{out.stderr}")
    return json.loads(out.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--web", help="a node_modules folder holding onnxruntime-web: also check in WebAssembly")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    a, cal = load_quality()
    b, temperature = load_recognition()
    e = joblib.load(D.ARTIFACTS / "confidence" / "model_e.joblib")
    names_a = list(a["shared"].named_steps["prep"].get_feature_names_out())

    built = {
        "quality": graphs.quality(booster(a["shared"]), {f: booster(p) for f, p in a["per_exercise"].items()},
                                  names_a, float(cal["calibrator"].m.coef_[0, 0]),
                                  float(cal["calibrator"].m.intercept_[0])),
        "recognition": graphs.recognition(booster(b["model"].model), len(b["inputs"]), len(b["classes"]), temperature),
        "confidence": graphs.confidence(e, names_a, list(D.APP_EXERCISES))}
    data = {"quality": quality_rows(a, cal), "recognition": recognition_rows(b, temperature),
            "confidence": confidence_rows(e, a)}
    print(f"graphs and Python answers ready in {time.time() - t0:.0f} s", flush=True)
    spec = specs(a, cal, b, temperature, e, names_a, data["quality"][0], data["recognition"][0])

    results, files = {}, {}
    for name, model in built.items():
        rows, X, ref = data[name]
        sess = session(model)
        got, diffs = compare(sess, X, ref)
        res = {"rows": len(X), "max_diff": diffs, "ok": all(v <= TOL for v in diffs.values())} | timing(sess, X)
        if name == "quality":
            t = rows.family.map(cal["thresholds"]).to_numpy()
            res["decisions_changed"] = int(((got["p_incorrect_calibrated"] >= t)
                                            != (ref["p_incorrect_calibrated"] >= t)).sum())
        elif name == "recognition":
            res["decisions_changed"] = int((got["probabilities_calibrated"].argmax(1)
                                            != ref["probabilities_calibrated"].argmax(1)).sum())
        else:
            res["decisions_changed"] = int(((got["confidence"] <= e["alert"]["max_model_confidence"])
                                            != (ref["confidence"] <= e["alert"]["max_model_confidence"])).sum())
        files[name] = write_package(name, model, spec[name], X, got, example_rows(rows))
        res["bytes"] = files[name]["bytes"]
        results[name] = res
        print(f"{name}: {res}", flush=True)

    sizes = {"quality": [trees.ensemble_node(booster(a["shared"]), "x", "y")[1]]
             + [trees.ensemble_node(booster(p), "x", "y")[1] for p in a["per_exercise"].values()],
             "recognition": [trees.ensemble_node(booster(b["model"].model), "x", "y")[1]]}
    manifest = {"bundle": VERSION, "made": dt.date.today().isoformat(),
                "models": {n: {"version": spec[n]["model_version"], "files": [f["file"], f"{n}/model.json"],
                               "bytes": f["bytes"]} for n, f in files.items()},
                "runtime": "onnxruntime-web (WebAssembly); inputs float64; ai.onnx.ml opset 5 (TreeEnsemble)"}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    web = web_check(args.web) if args.web else None
    report(results, sizes, web, spec, time.time() - t0)
    print(f"done in {time.time() - t0:.0f} s; bundle: {OUT}; report: {D.REPORTS / 'phase5_export.md'}")
    if not all(r["ok"] for r in results.values()) or (web and not web.get("ok")):
        sys.exit("an exported model does not give Python's answers: see the report")


def report(results: dict, sizes: dict, web: dict | None, spec: dict, seconds: float) -> None:
    names = {"quality": "A quality", "recognition": "B recognition", "confidence": "E confidence"}
    rows = []
    for n, r in results.items():
        rows.append({"model": names[n], "file size": f"{r['bytes'] / 1e6:.2f} MB", "rows checked": r["rows"],
                     "largest difference from Python": "; ".join(f"{k} {v:.1e}" for k, v in r["max_diff"].items()),
                     "decisions changed": r["decisions_changed"], "same as Python": "yes" if r["ok"] else "**NO**",
                     "time per rep (Python onnxruntime, 1 thread)": f"{r['median_ms']:.3f} ms (p95 {r['p95_ms']:.3f})"})
    tree_rows = [{"model": names[n], "part": i, **s} for n, parts in sizes.items() for i, s in enumerate(parts)]
    md = ["# Phase 5, part 2 (EXPORT TO ONNX) report", "",
          f"Made by `python -m models.export.bundle` in {seconds:.0f} s. Bundle `{VERSION}` in "
          f"`models/artifacts/bundle/{VERSION}/` (not in git; phase 11 puts it in `frontend/public/models/`).", "",
          "Each model is one `model.onnx` (inputs and outputs in 64-bit floats) with a `model.json` (inputs in order, "
          "outputs, thresholds, calibration, confidence table, training data and licences) and an `examples.json` "
          "(20 rows of inputs and the expected outputs, for the app's tests). Calibration (A, B) and the confidence "
          "mapping (E) are built into the graphs, so the app reads the final numbers directly.", "",
          "## The checks", "",
          "Every output compared with the Python model on every row of the training people (the test people are not "
          "touched). Decisions: A = incorrect at the exercise's threshold, B = the top class, E = confidence <= 0.2.",
          "", md_table(pd.DataFrame(rows)), "",
          "The trees are copied from LightGBM's own model dump with 64-bit split points (`models/export/trees.py`). "
          "The usual converter (onnxmltools) rounds split points to 32-bit floats: on model A that changed 404 of "
          "9,855 probabilities by up to 0.005 (no decisions), so it is not used.", "",
          "## Size", "", md_table(pd.DataFrame(tree_rows)), ""]
    big = [names[n] for n, r in results.items() if r["bytes"] > 2e6]
    if big:
        md += [f"Above the guide's aim of 2 MB for tree models: {', '.join(big)}. The file is downloaded once per "
               "bundle version and cached by the browser; if it matters on phones, a smaller model (fewer trees, "
               "checked with the ladder rule) is the fix, not 32-bit rounding.", ""]
    if web:
        wrows = [{"model": names[n], "largest difference from Python": f"{w['max_diff']:.1e}",
                  "same as Python": "yes" if w["ok"] else "**NO**", "load": f"{w['load_ms']:.0f} ms",
                  "time per rep": f"{w['median_ms']:.3f} ms (p95 {w['p95_ms']:.3f})"} for n, w in web["models"].items()]
        md += ["## In onnxruntime-web (WebAssembly)", "",
               f"`models/export/web_check.mjs`: onnxruntime-web {web['version']} on Node {web['node']}, one thread, "
               "the `examples.json` rows, one rep at a time. A phone's browser will be slower than this laptop; the "
               "guide's target is under 10 ms per rep.", "", md_table(pd.DataFrame(wrows)), ""]
    else:
        md += ["## In onnxruntime-web", "", "Not run (`--web` not given).", ""]
    md += ["## What the app needs (phase 11)", "",
           "- Inputs of A and E: the same vector of 196 numbers per finished rep (names in `quality/model.json`). "
           "B: 184 numbers per 2-second window.",
           "- The features must be computed exactly like the pipeline (guide 08 §3, feature parity test).",
           f"- A's decision thresholds: {json.dumps(spec['quality']['decision']['thresholds'])}.",
           f"- E: alert rule unchanged ({json.dumps(spec['confidence']['alert'])}); the mapping is in the graph.",
           "- Licence: A and B are trained with KERAAL (CC BY-NC-SA): fine for the DEPI project, retrain without it "
           "for a product. E uses no KERAAL data.", ""]
    write("phase5_export", md)


if __name__ == "__main__":
    main()
