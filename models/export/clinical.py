"""Phase 11 follow-up: model D (the KIMORE clinical score) as an ONNX file for the browser.

    python -m models.export.clinical [--web <node_modules>]

Adds clinical/model.onnx, model.json and examples.json to the bundle models/artifacts/bundle/models-2026-11-28/ and
lists it in manifest.json. The graph is phase 7's D-2a LightGBM, copied tree by tree (models/export/trees.py, 64-bit):
  x [N, 57] -> ts [N]
  x = the 53 set numbers of `cols` in the saved order (set means of each rep's range / speed / spread of the 12 body
      signals, the spread of the range, and 5 extras: number of reps, mean duration, duration variation, mean range
      of the moving joint and its variation), then the one-hot of KIMORE's exercise
      [lifting_of_the_arms, lateral_tilt_of_the_trunk, trunk_rotation, squatting]
  ts = the clinical score on KIMORE's own scale, 10 to 50 (PO + CF, 0-25 each; not 0-100)
The app maps its exercises to KIMORE's: mini squat -> squatting; shoulder abduction and forward arm raise ->
lifting of the arms. The app builds a "set" the way KIMORE's sets are (the session's reps in groups of 5).
Checked against the Python model on the training people's sets only (the test people stay untouched).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

from models.clinical import sets as S
from models.common import data as D
from models.export import graphs

BUNDLE = D.ARTIFACTS / "bundle" / "models-2026-11-28"
APP_TO_KIMORE = {"squat": "squatting", "shoulder_abduction": "lifting_of_the_arms",
                 "forward_arm_raise": "lifting_of_the_arms"}
TOL = 1e-4                        # the output is 32-bit (see build)


def regressor_node(booster, input_name: str, output_name: str):
    """LightGBM regression -> one TreeEnsembleRegressor node (ai.onnx.ml opset 3), split points and leaf values in
    64-bit floats. Not the opset-5 TreeEnsemble of models/export/trees.py: for this model onnxruntime 1.22 sums that
    node wrongly (each tree is right alone, the sum of the first two is off by 38), while the arrays evaluated in
    plain Python give LightGBM's numbers."""
    dump = booster.dump_model()
    if int(dump["num_tree_per_iteration"]) != 1:
        raise ValueError("regression only")
    t_ids, n_ids, feats, modes, vals, true_ids, false_ids, miss = [], [], [], [], [], [], [], []
    tt, tn, tw = [], [], []
    for t, tree in enumerate(dump["tree_info"]):
        counter = [0]

        def visit(n):
            i = counter[0]
            counter[0] += 1
            t_ids.append(t)
            n_ids.append(i)
            if "leaf_value" in n:
                feats.append(0), modes.append("LEAF"), vals.append(0.0), true_ids.append(0), false_ids.append(0)
                miss.append(0)
                tt.append(t), tn.append(i), tw.append(float(n["leaf_value"]))
                return i
            if n.get("decision_type") != "<=" or n["missing_type"] == "Zero":
                raise ValueError("unsupported split")
            thr = float(n["threshold"])
            feats.append(int(n["split_feature"])), modes.append("BRANCH_LEQ"), vals.append(thr)
            true_ids.append(0), false_ids.append(0)
            miss.append(int(n["default_left"]) if n["missing_type"] == "NaN" else int(0.0 <= thr))
            pos = len(t_ids) - 1
            true_ids[pos] = visit(n["left_child"])
            false_ids[pos] = visit(n["right_child"])
            return i
        visit(tree["tree_structure"])
    return helper.make_node(
        "TreeEnsembleRegressor", [input_name], [output_name], domain="ai.onnx.ml", n_targets=1,
        aggregate_function="SUM", post_transform="NONE",
        nodes_treeids=t_ids, nodes_nodeids=n_ids, nodes_featureids=feats, nodes_modes=modes,
        nodes_values_as_tensor=helper.make_tensor("v", TensorProto.DOUBLE, [len(vals)], vals),
        nodes_truenodeids=true_ids, nodes_falsenodeids=false_ids, nodes_missing_value_tracks_true=miss,
        target_treeids=tt, target_nodeids=tn, target_ids=[0] * len(tt),
        target_weights_as_tensor=helper.make_tensor("w", TensorProto.DOUBLE, [len(tw)], tw))


def build(d: dict) -> tuple[onnx.ModelProto, list[str]]:
    names = [c for c in d["cols"] if c != "exercise"] + [f"exercise_{e}" for e in S.EXERCISES]
    tree = regressor_node(d["model"].named_steps["reg"].booster_, "x", "raw")
    axes = numpy_helper.from_array(np.array([1], dtype=np.int64), "axes")
    squeeze = helper.make_node("Squeeze", ["raw", "axes"], ["ts"])
    # TreeEnsembleRegressor's output is 32-bit (the splits are compared in 64-bit): at most ~4e-6 off on 10-50
    g = helper.make_graph([tree, squeeze], "clinical", [helper.make_tensor_value_info("x", TensorProto.DOUBLE,
                                                                                      ["N", len(names)])],
                          [helper.make_tensor_value_info("ts", TensorProto.FLOAT, ["N"])], initializer=[axes])
    m = helper.make_model(g, opset_imports=[helper.make_opsetid("", 17), helper.make_opsetid("ai.onnx.ml", 3)],
                          producer_name="ai-physical-therapy",
                          doc_string="Model D: KIMORE's clinical score (10-50) of one set of reps.")
    m.ir_version = graphs.IR_VERSION
    onnx.checker.check_model(m)
    return m, names


def write_fixture(path: str, train, reps, X, ts, names, n: int = 12) -> None:
    """A few training sets of each app-mapped KIMORE exercise: their reps' numbers as the app has them, and the
    inputs and score Python gives (the app's set numbers must match them)."""
    need = sorted({c.rsplit("__", 1)[0] for c in names if c.endswith(("__mean", "__std"))} |
                  {f"{s}__range" for v in S.MOVING.values() for s in v})
    rows = []
    for ex in ("squatting", "lifting_of_the_arms"):
        for i in train.index[train.exercise == ex][:n // 2]:
            r = reps[reps.set_id == train.set_id[i]]
            rows.append({"set_id": train.set_id[i], "exercise": ex,
                         "reps": [{"durationS": float(d), "summary": {c: (None if not np.isfinite(v) else float(v))
                                                                      for c, v in zip(need, rr, strict=True)}}
                                  for d, rr in zip(r.duration_s, r[need].to_numpy(dtype=float), strict=True)],
                         "x": [None if not np.isfinite(v) else float(v) for v in X[i]], "ts": float(ts[i])})
    Path(path).write_text(json.dumps({"names": names, "sets": rows}), encoding="utf-8")
    print(f"fixture: {len(rows)} sets -> {path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixture", help="also write the app's parity test data (KIMORE training sets) here")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    d = joblib.load(D.ARTIFACTS / "clinical" / "model_d.joblib")
    if d["kind"] != "lgbm":
        sys.exit("model D is not the LightGBM step")
    t_all, reps = S.set_table()
    train = t_all[t_all.split == "train"].reset_index(drop=True)
    model, names = build(d)
    X = d["model"].named_steps["prep"].transform(train[d["cols"]]).astype(np.float64)
    if X.shape[1] != len(names):
        sys.exit(f"{X.shape[1]} prepared columns, expected {len(names)}")
    want = d["model"].predict(train[d["cols"]])
    o = ort.SessionOptions()
    o.intra_op_num_threads = o.inter_op_num_threads = 1
    sess = ort.InferenceSession(model.SerializeToString(), o, providers=["CPUExecutionProvider"])
    got = sess.run(["ts"], {"x": X})[0]
    diff = float(np.abs(got - want).max())
    one = {"x": X[:1]}
    for _ in range(10):
        sess.run(None, one)
    ts = []
    for _ in range(200):
        a = time.perf_counter()
        sess.run(None, one)
        ts.append((time.perf_counter() - a) * 1000)
    out = BUNDLE / "clinical"
    out.mkdir(parents=True, exist_ok=True)
    onnx.save(model, out / "model.onnx")
    spec = {"model_version": "clinical-1.0", "made": dt.date.today().isoformat(),
            "step": d["step"], "inputs": {"dtype": "float64", "shape": ["N", len(names)], "names": names,
                                          "how": "set numbers of one set of reps, then the one-hot of KIMORE's "
                                                 "exercise"},
            "outputs": {"ts": "KIMORE's clinical score, 10 to 50 (not 0-100); higher = better"},
            "kimore_exercises": list(S.EXERCISES), "app_to_kimore": APP_TO_KIMORE,
            "set": {"size": 5, "rule": "the session's reps in order, in groups of 5 (a last group of 3 or 4 reps "
                                       "counts; fewer is dropped); the session score is the mean of its sets"},
            "moving_signals": {k: list(v) for k, v in S.MOVING.items()},
            "app_use": "once per finished session, shown to the physiotherapist only, as a trial",
            "final_test": "phase 10: MAE 6.37 vs 8.19 for the mean (all 53 test sets); squatting 8.81 vs 8.18 (worse "
                          "than the mean), lifting of the arms 4.56 vs 6.07; MobiPhysio rank rho -0.35",
            "licence": "trained on KIMORE (the authors' terms)"}
    (out / "model.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    ex = {"inputs": [[None if not np.isfinite(v) else float(v) for v in row] for row in X[:20]],
          "outputs": {"ts": got[:20].tolist()}}
    (out / "examples.json").write_text(json.dumps(ex), encoding="utf-8")
    man = json.loads((BUNDLE / "manifest.json").read_text(encoding="utf-8"))
    man["models"]["clinical"] = {"version": "clinical-1.0", "files": ["clinical/model.onnx", "clinical/model.json"],
                                 "bytes": (out / "model.onnx").stat().st_size}
    (BUNDLE / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    if args.fixture:
        write_fixture(args.fixture, train, reps, X, got, names)
    size = (out / "model.onnx").stat().st_size / 1e3
    print(f"sets {len(train)}: max diff {diff:.2e}; {len(names)} inputs; file {size:.0f}"
          f" kB; {np.median(ts):.3f} ms per set; {time.time() - t0:.0f} s")
    if diff > TOL:
        sys.exit("the ONNX file does not give Python's answers")


if __name__ == "__main__":
    main()
