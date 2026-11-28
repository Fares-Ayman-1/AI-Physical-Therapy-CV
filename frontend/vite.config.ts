/// <reference types="vitest/config" />
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { gzipSync } from 'node:zlib'

import react from '@vitejs/plugin-react'
import type { Plugin } from 'vite'
import { defineConfig } from 'vite'

// Arabic pages arrive with <html lang="ar" dir="rtl"> already set, so they never flash left to right.
// In production FastAPI does the same (backend/app/main.py); this is the development server's copy.
function htmlLang(): Plugin {
  return {
    name: 'html-lang',
    transformIndexHtml(html, ctx) {
      const url = ctx.originalUrl ?? ctx.path
      return /^\/ar(\/|\?|$)/.test(url) ? html.replace('<html lang="en" dir="ltr">', '<html lang="ar" dir="rtl">') : html
    },
  }
}

// MediaPipe's WebAssembly runtime is served by this app at /mediapipe/wasm (no third-party script host):
// straight from node_modules in development, copied into the build otherwise.
const WASM_DIR = join(import.meta.dirname, 'node_modules/@mediapipe/tasks-vision/wasm')
function mediapipeWasm(): Plugin {
  return {
    name: 'mediapipe-wasm',
    configureServer(server) {
      server.middlewares.use('/mediapipe/wasm', (req, res, next) => {
        const name = (req.url ?? '').split('?')[0].replace(/^\//, '')
        if (!/^[\w.-]+$/.test(name)) return next()
        try {
          const body = readFileSync(join(WASM_DIR, name))
          res.setHeader('Content-Type', name.endsWith('.wasm') ? 'application/wasm' : 'text/javascript')
          res.end(body)
        } catch {
          next()
        }
      })
    },
    generateBundle() {
      for (const name of readdirSync(WASM_DIR)) {
        this.emitFile({ type: 'asset', fileName: `mediapipe/wasm/${name}`, source: readFileSync(join(WASM_DIR, name)) })
      }
    },
  }
}

// onnxruntime-web's WebAssembly runtime (the AI models, live/model/quality.ts) is served by this app at
// /ort/<version>, the same way: from node_modules in development, copied into the build otherwise. The version in
// the path lets browsers keep the files for a year. The build also writes gzip copies (the .wasm is 11 MB, 3 MB
// compressed), which FastAPI sends to browsers that accept gzip.
const ORT_DIR = join(import.meta.dirname, 'node_modules/onnxruntime-web/dist')
const ORT_VERSION = JSON.parse(readFileSync(join(ORT_DIR, '../package.json'), 'utf8')).version as string
const ORT_FILES = ['ort-wasm-simd-threaded.wasm', 'ort-wasm-simd-threaded.mjs']
function ortWasm(): Plugin {
  return {
    name: 'ort-wasm',
    configureServer(server) {
      server.middlewares.use(`/ort/${ORT_VERSION}`, (req, res, next) => {
        const name = (req.url ?? '').split('?')[0].replace(/^\//, '')
        if (!ORT_FILES.includes(name)) return next()
        res.setHeader('Content-Type', name.endsWith('.wasm') ? 'application/wasm' : 'text/javascript')
        res.end(readFileSync(join(ORT_DIR, name)))
      })
    },
    generateBundle() {
      for (const name of ORT_FILES) {
        const source = readFileSync(join(ORT_DIR, name))
        this.emitFile({ type: 'asset', fileName: `ort/${ORT_VERSION}/${name}`, source })
        this.emitFile({ type: 'asset', fileName: `ort/${ORT_VERSION}/${name}.gz`, source: gzipSync(source, { level: 9 }) })
      }
    },
  }
}

// The AI model files (public/models/<bundle>/**/*.onnx) get gzip copies in the build too (15 MB, 9 MB compressed).
const MODELS_DIR = join(import.meta.dirname, 'public/models')
function modelsGzip(): Plugin {
  return {
    name: 'models-gzip',
    generateBundle() {
      for (const rel of readdirSync(MODELS_DIR, { recursive: true }) as string[]) {
        if (!rel.endsWith('.onnx')) continue
        const name = `models/${rel.replace(/\\/g, '/')}.gz`
        this.emitFile({ type: 'asset', fileName: name, source: gzipSync(readFileSync(join(MODELS_DIR, rel)), { level: 9 }) })
      }
    },
  }
}

// In development the app runs on :5173 and /api is forwarded to FastAPI on :8000, so the browser sees one
// origin, as in production (where FastAPI serves the built app itself).
export default defineConfig({
  plugins: [react(), htmlLang(), mediapipeWasm(), ortWasm(), modelsGzip()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
    // design/tokens/tokens.css lives outside this folder
    fs: { allow: ['..'] },
  },
  test: {
    environment: 'node',
  },
})
