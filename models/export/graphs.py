"""The ONNX graphs of models A, B and E. Everything is computed in 64-bit floats, so the browser gives the same
numbers as Python (the app computes its features in JavaScript, which uses 64-bit floats too).

  A  quality       x [N, 196] -> p_incorrect, p_incorrect_calibrated  [N]
                   the shared LightGBM, or the exercise's own LightGBM where one was kept (chosen by the exercise's
                   one-hot input), then the sigmoid calibration of phase 4
  B  recognition   x [N, 184] -> probabilities, probabilities_calibrated  [N, 7]
                   LightGBM's softmax, then temperature scaling (phase 4)
  E  confidence    x [N, 196] (the same vector as A) -> score, confidence  [N]
                   per app exercise: fill + scale, Mahalanobis on the principal components + residual, then the
                   share of held-out normal reps that look less normal, then the stretched mapping; the planned
                   exercise's one-hot input picks the result (0 for an exercise without a detector)
"""
from __future__ import annotations

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

from . import trees

OPSETS = [helper.make_opsetid("", 17), helper.make_opsetid("ai.onnx.ml", 5)]
IR_VERSION = 9
DOUBLE = TensorProto.DOUBLE
EPS = 1e-6                                              # models.common.calibrate.EPS


class Builder:
    """Small helper: unique names, constants and nodes of one graph."""

    def __init__(self):
        self.nodes, self.inits, self.n = [], [], 0

    def name(self, base: str) -> str:
        self.n += 1
        return f"{base}_{self.n}"

    def const(self, value, base: str = "c", dtype=np.float64) -> str:
        n = self.name(base)
        self.inits.append(numpy_helper.from_array(np.asarray(value, dtype=dtype), n))
        return n

    def op(self, op_type: str, inputs: list[str], base: str | None = None, out: str | None = None, **attrs) -> str:
        out = out or self.name(base or op_type.lower())
        self.nodes.append(helper.make_node(op_type, inputs, [out], **attrs))
        return out

    def model(self, inputs, outputs, doc: str) -> onnx.ModelProto:
        g = helper.make_graph(self.nodes, "graph", inputs, outputs, initializer=self.inits)
        m = helper.make_model(g, opset_imports=OPSETS, producer_name="ai-physical-therapy", doc_string=doc)
        m.ir_version = IR_VERSION
        onnx.checker.check_model(m)
        return m


def _io(name: str, width) -> onnx.ValueInfoProto:
    return helper.make_tensor_value_info(name, DOUBLE, ["N"] if width is None else ["N", width])


def _column(b: Builder, x: str, index: int) -> str:
    """x[:, index] as [N, 1]."""
    return b.op("Gather", [x, b.const([index], "col", np.int64)], "column", axis=1)


# ---------------------------------------------------------------- A
def quality(shared, per_exercise: dict, feature_names: list[str], coef: float, intercept: float) -> onnx.ModelProto:
    b = Builder()
    node, _ = trees.ensemble_node(shared, "x", "raw_shared", name="shared")
    b.nodes.append(node)
    raw = "raw_shared"
    for fam, booster in per_exercise.items():
        node, _ = trees.ensemble_node(booster, "x", f"raw_{fam}", name=fam)
        b.nodes.append(node)
        is_fam = b.op("Equal", [_column(b, "x", feature_names.index(f"family_{fam}")), b.const(1.0)], "is_" + fam)
        raw = b.op("Where", [is_fam, f"raw_{fam}", raw], "raw")
    p = b.op("Squeeze", [b.op("Sigmoid", [raw]), b.const([1], "axes", np.int64)], out="p_incorrect")
    pc = b.op("Clip", [p, b.const(EPS), b.const(1 - EPS)])
    logit = b.op("Log", [b.op("Div", [pc, b.op("Sub", [b.const(1.0), pc])])])
    z = b.op("Add", [b.op("Mul", [logit, b.const(coef)]), b.const(intercept)])
    b.op("Sigmoid", [z], out="p_incorrect_calibrated")
    return b.model([_io("x", len(feature_names))], [_io("p_incorrect", None), _io("p_incorrect_calibrated", None)],
                   "Model A: P(the rep is incorrect), raw and calibrated.")


# ---------------------------------------------------------------- B
def recognition(booster, n_features: int, n_classes: int, temperature: float) -> onnx.ModelProto:
    b = Builder()
    node, info = trees.ensemble_node(booster, "x", "raw", name="trees")
    if info["outputs"] != n_classes:
        raise ValueError(f"the model has {info['outputs']} outputs, expected {n_classes}")
    b.nodes.append(node)
    p = b.op("Softmax", ["raw"], out="probabilities", axis=1)
    z = b.op("Div", [b.op("Log", [b.op("Clip", [p, b.const(EPS), b.const(1.0)])]), b.const(temperature)])
    b.op("Softmax", [z], out="probabilities_calibrated", axis=1)
    outputs = [_io("probabilities", n_classes), _io("probabilities_calibrated", n_classes)]
    return b.model([_io("x", n_features)], outputs,
                   "Model B: probabilities of the 7 classes, raw and temperature-scaled.")


# ---------------------------------------------------------------- E
def _mahalanobis(b: Builder, x: str, det, idx: list[int], fam: str) -> str:
    X = b.op("Gather", [x, b.const(idx, "cols_" + fam, np.int64)], "inputs_" + fam, axis=1)
    filled = b.op("Where", [b.op("IsNaN", [X]), b.const(det.fill, "fill_" + fam), X])
    Z = b.op("Div", [b.op("Sub", [filled, b.const(det.mean, "mean_" + fam)]), b.const(det.sd, "sd_" + fam)])
    Y = b.op("MatMul", [Z, b.const(det.components.T, "components_" + fam)])
    D = b.op("Sub", [Y, b.const(det.location, "location_" + fam)])
    t2 = b.op("ReduceSum", [b.op("Mul", [b.op("MatMul", [D, b.const(det.precision, "precision_" + fam)]), D]),
                            b.const([1], "axes", np.int64)], keepdims=0)
    if not det.residual:
        return t2
    R = b.op("Sub", [Z, b.op("MatMul", [Y, b.const(det.components, "components_" + fam)])])
    q = b.op("ReduceSum", [b.op("Mul", [R, R]), b.const([1], "axes", np.int64)], keepdims=0)
    return b.op("Add", [b.op("Div", [t2, b.const(det.t2_scale)]), b.op("Div", [q, b.const(det.q_scale)])],
                "score_" + fam)


def _confidence(b: Builder, score: str, held_out: np.ndarray, at: float, to: float, fam: str) -> str:
    """The share of held-out normal scores above the score, then the stretched mapping (detectors.stretch)."""
    ref = b.const(np.sort(held_out)[None, :], "held_out_" + fam)
    s = b.op("Unsqueeze", [score, b.const([1], "axes", np.int64)])
    above = b.op("Cast", [b.op("Less", [s, ref])], to=DOUBLE)
    c = b.op("ReduceMean", [above], axes=[1], keepdims=0)        # opset 17: axes is an attribute here
    if at == to:
        return c
    low = b.op("Mul", [b.op("Div", [c, b.const(at)]), b.const(to)])
    high = b.op("Add", [b.const(to), b.op("Mul", [b.op("Div", [b.op("Sub", [c, b.const(at)]), b.const(1 - at)]),
                                                  b.const(1 - to)])])
    return b.op("Where", [b.op("LessOrEqual", [c, b.const(at)]), low, high], "confidence_" + fam)


def confidence(final: dict, feature_names: list[str], families: list[str]) -> onnx.ModelProto:
    if final["kind"] != "mahalanobis":
        raise ValueError(f"export of a {final['kind']} detector is not written (the chosen one is Mahalanobis)")
    b = Builder()
    idx = [feature_names.index(c) for c in final["cols"]]
    m = final["mapping"]
    scores, confs = [], []
    for fam in families:
        sc = _mahalanobis(b, "x", final["detectors"][fam], idx, fam)
        scores.append(sc)
        confs.append(_confidence(b, sc, final["held_out_normal"][fam], m["at"], m["to"], fam))
    onehot = b.op("Gather", ["x", b.const([feature_names.index(f"family_{f}") for f in families], "family", np.int64)],
                  "planned", axis=1)
    axes = b.const([1], "axes", np.int64)
    for parts, out in ((scores, "score"), (confs, "confidence")):
        stacked = b.op("Concat", [b.op("Unsqueeze", [p, axes]) for p in parts], axis=1)
        b.op("ReduceSum", [b.op("Mul", [stacked, onehot]), axes], out=out, keepdims=0)
    return b.model([_io("x", len(feature_names))], [_io("score", None), _io("confidence", None)],
                   "Model E: how normal the rep looks for the planned exercise (score: higher = less normal; "
                   "confidence 0-1).")
