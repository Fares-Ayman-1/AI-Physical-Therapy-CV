"""LightGBM -> ONNX with LightGBM's own numbers, in 64-bit floats.

The usual converter (onnxmltools) writes the split points as 32-bit floats, so a feature that lies between the
32- and 64-bit version of a split point goes the other way (measured on model A: 404 of 9,855 reps differ, by up
to 0.005). Here every tree is copied from LightGBM's model dump into one ONNX `TreeEnsemble` node (ai.onnx.ml
opset 5), which keeps split points and leaf values in 64-bit floats, so the raw scores are LightGBM's own.

LightGBM's missing values, copied exactly:
  missing_type "NaN"   a missing feature goes to the side LightGBM learned (default_left)
  missing_type "None"  a missing feature is treated as 0.0 (LightGBM does this), so it goes where 0.0 goes
  missing_type "Zero"  not supported (zero_as_missing is not used in this project): refused
"""
from __future__ import annotations

import numpy as np
from onnx import helper, numpy_helper

LEQ = 0                         # TreeEnsemble nodes_modes: BRANCH_LEQ (x <= split goes to the "true" side)


def ensemble_node(booster, input_name: str, output_name: str, name: str = "trees"):
    """One TreeEnsemble node giving LightGBM's raw score: [N, 1] (binary) or [N, classes] (multiclass)."""
    dump = booster.dump_model()
    per_round = int(dump["num_tree_per_iteration"])
    feat, splits, true_id, true_leaf, false_id, false_leaf, missing_true = [], [], [], [], [], [], []
    leaf_target, leaf_weight, roots = [], [], []

    def leaf(value: float, target: int) -> int:
        leaf_target.append(target)
        leaf_weight.append(float(value))
        return len(leaf_weight) - 1

    def visit(n: dict, target: int) -> int:
        """Adds the internal node `n` (and below it); returns its index."""
        if n.get("decision_type") != "<=":
            raise ValueError(f"unsupported split {n.get('decision_type')!r} (categorical splits are not used)")
        if n["missing_type"] == "Zero":
            raise ValueError("missing_type Zero is not supported")
        i = len(feat)
        feat.append(int(n["split_feature"]))
        thr = float(n["threshold"])
        splits.append(thr)
        missing_true.append(int(n["default_left"]) if n["missing_type"] == "NaN" else int(0.0 <= thr))
        for lst in (true_id, true_leaf, false_id, false_leaf):
            lst.append(0)
        for child, ids, is_leaf in ((n["left_child"], true_id, true_leaf), (n["right_child"], false_id, false_leaf)):
            if "leaf_value" in child:
                ids[i], is_leaf[i] = leaf(child["leaf_value"], target), 1
            else:
                ids[i], is_leaf[i] = visit(child, target), 0
        return i

    for t, tree in enumerate(dump["tree_info"]):
        target = t % per_round
        s = tree["tree_structure"]
        if "leaf_value" in s:                    # a tree without a split: one node whose both sides are the leaf
            i = len(feat)
            j = leaf(s["leaf_value"], target)
            feat.append(0)
            splits.append(np.inf)
            missing_true.append(1)
            true_id.append(j), true_leaf.append(1), false_id.append(j), false_leaf.append(1)
            roots.append(i)
        else:
            roots.append(visit(s, target))

    node = helper.make_node(
        "TreeEnsemble", [input_name], [output_name], name=name, domain="ai.onnx.ml",
        aggregate_function=1, post_transform=0, n_targets=per_round, tree_roots=roots,
        nodes_featureids=feat, nodes_modes=numpy_helper.from_array(np.zeros(len(feat), dtype=np.uint8)),
        nodes_splits=numpy_helper.from_array(np.asarray(splits, dtype=np.float64)),
        nodes_truenodeids=true_id, nodes_trueleafs=true_leaf, nodes_falsenodeids=false_id,
        nodes_falseleafs=false_leaf, nodes_missing_value_tracks_true=missing_true,
        leaf_targetids=leaf_target, leaf_weights=numpy_helper.from_array(np.asarray(leaf_weight, dtype=np.float64)))
    return node, {"trees": len(roots), "nodes": len(feat), "leaves": len(leaf_weight), "outputs": per_round}
