# Phase 11, part 1 (EXPORT OF B-5a AND E-4b) report

Made by `python -m models.export.advanced` in 74 s. Bundle `models-2026-11-28` (`models/artifacts/bundle/`, not in git): model A unchanged (quality-1.0), model B = phase 6's B-5a (recognition-2.0), model E = phase 9's E-4b (confidence-2.0).

Checked on training people's reps only (the test people are not used again): the ONNX files against the Python models of phase 10 (`models/final/load.py`), with the windows and the 64-frame resampling made as the app will make them.

| model                  |   reps checked | largest difference                           | decisions changed                     | time per rep (onnxruntime, 1 thread)   |
|:-----------------------|---------------:|:---------------------------------------------|:--------------------------------------|:---------------------------------------|
| B-5a (recognition-2.0) |            600 | 1.7e-07 (probabilities)                      | 0 top classes                         | trees 1.05 ms + ST-GCN 10.77 ms        |
| E-4b (confidence-2.0)  |            600 | 3.4e-07 (score, relative); confidence 0.0000 | 0 alert decisions (confidence <= 0.2) | 0.63 ms                                |

| file                   |   MB |
|:-----------------------|-----:|
| recognition/trees.onnx | 8.48 |
| recognition/stgcn.onnx | 2.97 |
| confidence/model.onnx  | 2.09 |

E's confidence moves in steps of 1 / (held-out normal reps), at most 0.0333 here; a float32 difference in the network can move a rep across one step, which is why the confidence can differ slightly while the score agrees to float precision.

## onnxruntime-web (WebAssembly, Node)

| file                   | ok   |    max_diff |   load_ms |   median_ms |   p95_ms |
|:-----------------------|:-----|------------:|----------:|------------:|---------:|
| recognition/stgcn.onnx | True | 1.19209e-07 |   273.165 |     35.7224 |  43.1716 |
| confidence/model.onnx  | True | 3.7471e-06  |    47.276 |      1.415  |   2.4137 |

onnxruntime-web 1.22.0, Node v22.17.0.

## How the app uses them (phase 11 decision)

Both run once per finished rep and are stored for the therapist only: the recognised exercise and its probability, and the movement confidence. The patient sees no warning, and the abnormal-movement alert stays off (phase 10: B recognised 65.7 % of MobiPhysio's phone abduction reps; E's alert fired on 44 % of MobiPhysio sessions).
