# Phase 5, part 2 (EXPORT TO ONNX) report

Made by `python -m models.export.bundle` in 28 s. Bundle `models-2026-11-13` in `models/artifacts/bundle/models-2026-11-13/` (not in git; phase 11 puts it in `frontend/public/models/`).

Each model is one `model.onnx` (inputs and outputs in 64-bit floats) with a `model.json` (inputs in order, outputs, thresholds, calibration, confidence table, training data and licences) and an `examples.json` (20 rows of inputs and the expected outputs, for the app's tests). Calibration (A, B) and the confidence mapping (E) are built into the graphs, so the app reads the final numbers directly.

## The checks

Every output compared with the Python model on every row of the training people (the test people are not touched). Decisions: A = incorrect at the exercise's threshold, B = the top class, E = confidence <= 0.2.

| model         | file size   |   rows checked | largest difference from Python                          |   decisions changed | same as Python   | time per rep (Python onnxruntime, 1 thread)   |
|:--------------|:------------|---------------:|:--------------------------------------------------------|--------------------:|:-----------------|:----------------------------------------------|
| A quality     | 1.27 MB     |           9855 | p_incorrect 2.2e-16; p_incorrect_calibrated 2.9e-14     |                   0 | yes              | 0.120 ms (p95 0.313)                          |
| B recognition | 8.48 MB     |          10664 | probabilities 4.4e-16; probabilities_calibrated 4.4e-16 |                   0 | yes              | 1.512 ms (p95 2.085)                          |
| E confidence  | 0.44 MB     |           5258 | score 2.9e-11; confidence 0.0e+00                       |                   0 | yes              | 0.139 ms (p95 0.232)                          |

The trees are copied from LightGBM's own model dump with 64-bit split points (`models/export/trees.py`). The usual converter (onnxmltools) rounds split points to 32-bit floats: on model A that changed 404 of 9,855 probabilities by up to 0.005 (no decisions), so it is not used.

## Size

| model         |   part |   trees |   nodes |   leaves |   outputs |
|:--------------|-------:|--------:|--------:|---------:|----------:|
| A quality     |      0 |    1000 |   34000 |    35000 |         1 |
| A quality     |      1 |     400 |    2557 |     2957 |         1 |
| B recognition |      0 |    5250 |  239318 |   244568 |         7 |

Above the guide's aim of 2 MB for tree models: B recognition. The file is downloaded once per bundle version and cached by the browser; if it matters on phones, a smaller model (fewer trees, checked with the ladder rule) is the fix, not 32-bit rounding.

## In onnxruntime-web (WebAssembly)

`models/export/web_check.mjs`: onnxruntime-web 1.22.0 on Node v22.17.0, one thread, the `examples.json` rows, one rep at a time. A phone's browser will be slower than this laptop; the guide's target is under 10 ms per rep.

| model         |   largest difference from Python | same as Python   | load   | time per rep         |
|:--------------|---------------------------------:|:-----------------|:-------|:---------------------|
| A quality     |                          0       | yes              | 206 ms | 0.124 ms (p95 0.361) |
| B recognition |                          2.2e-16 | yes              | 181 ms | 1.048 ms (p95 1.643) |
| E confidence  |                          4.5e-12 | yes              | 19 ms  | 0.241 ms (p95 0.616) |

## What the app needs (phase 11)

- Inputs of A and E: the same vector of 196 numbers per finished rep (names in `quality/model.json`). B: 184 numbers per 2-second window.
- The features must be computed exactly like the pipeline (guide 08 §3, feature parity test).
- A's decision thresholds: {"elbow_flexion": 0.4417, "knee_extension": 0.4417, "other": 0.4417, "shoulder_abduction": 0.4417, "shoulder_flexion": 0.4417, "sit_to_stand": 0.4417, "squat": 0.4417}.
- E: alert rule unchanged ({"max_model_confidence": 0.2, "min_share_of_reps": 0.5, "rule": "abnormal_movement fires when >= min_share_of_reps of a session's reps have confidence <= max_model_confidence"}); the mapping is in the graph.
- Licence: A and B are trained with KERAAL (CC BY-NC-SA): fine for the DEPI project, retrain without it for a product. E uses no KERAAL data.
