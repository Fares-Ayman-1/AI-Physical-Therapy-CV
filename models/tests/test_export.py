"""
Tests for the ONNX export: the LightGBM copy gives LightGBM's own numbers (missing values included), and the
graphs of models A, B and E give what the Python models give.

    python -m pytest models/tests        (or)        python models/tests/test_export.py
"""
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from lightgbm import LGBMClassifier
from onnx import TensorProto, helper

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.common import calibrate as K  # noqa: E402
from models.confidence import detectors as DT  # noqa: E402
from models.export import graphs, trees  # noqa: E402


def _data(n=600, d=6, classes=2, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, d))
    y = (X[:, 0] + 0.5 * X[:, 1] > 0).astype(int) if classes == 2 else np.digitize(X[:, 0], [-0.5, 0.5])
    X[rng.random(n) < 0.15, 2] = np.nan                                   # missing while training: type "NaN"
    return X, y


def _fit(X, y, **kw):
    return LGBMClassifier(n_estimators=40, num_leaves=7, min_child_samples=5, verbose=-1, n_jobs=1,
                          deterministic=True, **kw).fit(X, y)


def _run(model, X):
    sess = ort.InferenceSession(model.SerializeToString(), providers=["CPUExecutionProvider"])
    names = [o.name for o in sess.get_outputs()]
    return dict(zip(names, sess.run(None, {"x": X}), strict=True))


def _raw_model(booster, d, outputs):
    node, info = trees.ensemble_node(booster, "x", "y")
    g = helper.make_graph([node], "g", [helper.make_tensor_value_info("x", TensorProto.DOUBLE, ["N", d])],
                          [helper.make_tensor_value_info("y", TensorProto.DOUBLE, ["N", outputs])])
    m = helper.make_model(g, opset_imports=graphs.OPSETS)
    m.ir_version = graphs.IR_VERSION
    return m, info


# ---------------------------------------------------------------- the LightGBM copy
def test_trees_give_lightgbms_raw_scores_with_missing_values():
    X, y = _data()
    clf = _fit(X, y)
    test = X.copy()
    test[::4, 0] = np.nan          # never missing in training: LightGBM treats it as 0.0 (missing type "None")
    test[1::5, 2] = np.nan
    m, info = _raw_model(clf.booster_, X.shape[1], 1)
    got = _run(m, test)["y"][:, 0]
    assert info["trees"] == clf.booster_.num_trees()
    assert np.abs(got - clf.predict_proba(test, raw_score=True)).max() < 1e-12


def test_trees_multiclass():
    X, y = _data(classes=3)
    clf = _fit(X, y)
    m, info = _raw_model(clf.booster_, X.shape[1], 3)
    assert info["outputs"] == 3
    assert np.abs(_run(m, X)["y"] - clf.predict_proba(X, raw_score=True)).max() < 1e-12


# ---------------------------------------------------------------- the graphs
def test_quality_graph_picks_the_exercise_model_and_calibrates():
    X, y = _data()
    names = ["a", "b", "c", "d", "e", "family_squat"]
    X[:, 5] = (np.arange(len(X)) % 3 == 0).astype(float)                 # one-hot: is this rep a squat?
    shared, own = _fit(X, y), _fit(X[X[:, 5] == 1], y[X[:, 5] == 1])
    coef, intercept = 0.48, -0.23
    out = _run(graphs.quality(shared.booster_, {"squat": own.booster_}, names, coef, intercept), X)
    p = np.where(X[:, 5] == 1, own.predict_proba(X)[:, 1], shared.predict_proba(X)[:, 1])
    assert np.abs(out["p_incorrect"] - p).max() < 1e-12
    cal = K.BinaryCalibrator("sigmoid")
    cal.m = type("LR", (), {"predict_proba": lambda self, z: np.c_[1 - 1 / (1 + np.exp(-(z[:, 0] * coef + intercept))),
                                                                   1 / (1 + np.exp(-(z[:, 0] * coef + intercept)))]})()
    assert np.abs(out["p_incorrect_calibrated"] - cal(p)).max() < 1e-12


def test_recognition_graph_softmax_and_temperature():
    X, y = _data(classes=3)
    clf = _fit(X, y)
    out = _run(graphs.recognition(clf.booster_, X.shape[1], 3, 1.4), X)
    p = clf.predict_proba(X)
    assert np.abs(out["probabilities"] - p).max() < 1e-12
    assert np.abs(out["probabilities_calibrated"] - K.apply_temperature(p, 1.4)).max() < 1e-12


def test_confidence_graph_equals_python():
    rng = np.random.default_rng(3)
    names = [f"f{i}__mean" for i in range(8)] + ["family_squat", "family_sit_to_stand", "family_other"]
    cols = names[:8]
    X = rng.normal(size=(300, len(names)))
    fam = rng.integers(0, 3, size=len(X))
    X[:, 8:] = np.eye(3)[fam]
    X[::7, 3] = np.nan
    families = ["squat", "sit_to_stand"]
    dets = {f: DT.Mahalanobis(k=4, residual=True).fit(X[fam == i][:, :8] + i) for i, f in enumerate(families)}
    held = {f: np.sort(dets[f].score(rng.normal(size=(60, 8)) + i)) for i, f in enumerate(families)}
    final = {"kind": "mahalanobis", "cols": cols, "detectors": dets, "held_out_normal": held,
             "mapping": {"kind": "stretch", "at": 0.05, "to": 0.2}}
    out = _run(graphs.confidence(final, names, families), X)
    for i, f in enumerate(families):
        sel = fam == i
        s = dets[f].score(X[sel][:, :8])
        assert np.abs(out["score"][sel] - s).max() < 1e-9 * max(1.0, np.abs(s).max())
        assert np.array_equal(out["confidence"][sel], DT.stretch(DT.confidence(s, held[f]), 0.05, 0.2))
    assert (out["confidence"][fam == 2] == 0).all()                       # no detector for "other"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
