// Runs the phase 11 ONNX files (several inputs, float32 and float64) with onnxruntime-web (WebAssembly, the
// runtime the app uses) on each package's examples.json and compares the outputs with Python's onnxruntime.
// Prints one JSON line.
//
//   node models/export/web_check_multi.mjs <bundle folder> <node_modules folder holding onnxruntime-web>
//
// Called by `python -m models.export.advanced --web <node_modules folder>`.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { performance } from "node:perf_hooks";

const [bundle, nodeModules] = process.argv.slice(2);
const require = createRequire(path.join(path.resolve(nodeModules), "noop.js"));
const ort = require("onnxruntime-web");
ort.env.wasm.numThreads = 1;
ort.env.logLevel = "error";

const TOL = 1e-5;
const RUNS = 100;

function shapeOf(a) {
  const s = [];
  let x = a;
  while (Array.isArray(x)) { s.push(x.length); x = x[0]; }
  return s;
}
function tensor(rows, type) {
  const flat = rows.flat(Infinity).map((v) => (v === null ? NaN : v));
  const data = type === "float32" ? Float32Array.from(flat) : Float64Array.from(flat);
  return new ort.Tensor(type, data, shapeOf(rows));
}
function first(rows) { return [rows[0]]; }

async function check(file, feedsOf, want) {
  const t0 = performance.now();
  const sess = await ort.InferenceSession.create(readFileSync(file), { executionProviders: ["wasm"] });
  const loadMs = performance.now() - t0;
  const got = await sess.run(feedsOf(false));
  let maxDiff = 0, ok = true;
  for (const [key, w] of Object.entries(want)) {
    const flat = w.flat(Infinity);
    const g = got[key].data;
    if (g.length !== flat.length) { ok = false; continue; }
    flat.forEach((x, i) => {
      const d = Math.abs(g[i] - x);
      maxDiff = Math.max(maxDiff, d);
      if (!(d <= TOL * Math.max(1, Math.abs(x)))) ok = false;
    });
  }
  for (let i = 0; i < 10; i++) await sess.run(feedsOf(true));
  const times = [];
  for (let i = 0; i < RUNS; i++) {
    const feeds = feedsOf(true);
    const s = performance.now();
    await sess.run(feeds);
    times.push(performance.now() - s);
  }
  times.sort((a, b) => a - b);
  return { ok, max_diff: maxDiff, load_ms: loadMs, median_ms: times[RUNS >> 1], p95_ms: times[Math.floor(RUNS * 0.95)] };
}

const out = { ok: true, version: JSON.parse(readFileSync(path.join(path.resolve(nodeModules), "onnxruntime-web", "package.json"), "utf8")).version, node: process.version, models: {} };
const rec = JSON.parse(readFileSync(path.join(bundle, "recognition", "examples.json"), "utf8"));
const st = rec.inputs.stgcn;
out.models["recognition/stgcn.onnx"] = await check(path.join(bundle, "recognition", "stgcn.onnx"),
  (one) => ({ joints: tensor(one ? first(st.joints) : st.joints, "float32"),
              p_trees: tensor(one ? first(st.p_trees) : st.p_trees, "float32") }),
  rec.outputs);
const conf = JSON.parse(readFileSync(path.join(bundle, "confidence", "examples.json"), "utf8"));
out.models["confidence/model.onnx"] = await check(path.join(bundle, "confidence", "model.onnx"),
  (one) => ({ x: tensor(one ? first(conf.inputs.x) : conf.inputs.x, "float64"),
              seq: tensor(one ? first(conf.inputs.seq) : conf.inputs.seq, "float32") }),
  conf.outputs);
for (const m of Object.values(out.models)) out.ok &&= m.ok;
console.log(JSON.stringify(out));
