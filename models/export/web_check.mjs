// Runs the bundle's ONNX files with onnxruntime-web (WebAssembly, the runtime the app will use) on each
// package's examples.json rows and compares the outputs with Python's. Prints one JSON line.
//
//   node models/export/web_check.mjs <bundle folder> <node_modules folder holding onnxruntime-web>
//
// Called by `python -m models.export.bundle --web <node_modules folder>`.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { performance } from "node:perf_hooks";

const [bundle, nodeModules] = process.argv.slice(2);
const require = createRequire(path.join(path.resolve(nodeModules), "noop.js"));
const ort = require("onnxruntime-web");
ort.env.wasm.numThreads = 1;
ort.env.logLevel = "error";

const TOL = 1e-9;          // relative: |web - python| <= TOL * max(1, |python|)
const RUNS = 300;
const manifest = JSON.parse(readFileSync(path.join(bundle, "manifest.json"), "utf8"));
const out = { ok: true, version: ort.env.versions?.web ?? require("onnxruntime-web/package.json").version,
              node: process.version, models: {} };

for (const name of Object.keys(manifest.models)) {
  const dir = path.join(bundle, name);
  const ex = JSON.parse(readFileSync(path.join(dir, "examples.json"), "utf8"));
  const t0 = performance.now();
  const sess = await ort.InferenceSession.create(readFileSync(path.join(dir, "model.onnx")), {
    executionProviders: ["wasm"] });
  const loadMs = performance.now() - t0;
  const width = ex.inputs[0].length;
  const tensor = (rows) => new ort.Tensor("float64",
    Float64Array.from(rows.flat().map((v) => (v === null ? NaN : v))), [rows.length, width]);

  const got = await sess.run({ x: tensor(ex.inputs) });
  let maxDiff = 0, ok = true;
  for (const [key, want] of Object.entries(ex.outputs)) {
    const flatWant = want.flat();
    const g = got[key].data;
    if (g.length !== flatWant.length) { ok = false; continue; }
    flatWant.forEach((w, i) => {
      const d = Math.abs(g[i] - w);
      maxDiff = Math.max(maxDiff, d);
      if (!(d <= TOL * Math.max(1, Math.abs(w)))) ok = false;
    });
  }
  for (let i = 0; i < 20; i++) await sess.run({ x: tensor([ex.inputs[0]]) });
  const times = [];
  for (let i = 0; i < RUNS; i++) {
    const feeds = { x: tensor([ex.inputs[i % ex.inputs.length]]) };
    const s = performance.now();
    await sess.run(feeds);
    times.push(performance.now() - s);
  }
  times.sort((a, b) => a - b);
  out.models[name] = { ok, max_diff: maxDiff, load_ms: loadMs, median_ms: times[Math.floor(RUNS / 2)],
                       p95_ms: times[Math.floor(RUNS * 0.95)] };
  out.ok &&= ok;
}
console.log(JSON.stringify(out));
