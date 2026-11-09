/// <reference types="vitest/config" />
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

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

// In development the app runs on :5173 and /api is forwarded to FastAPI on :8000, so the browser sees one
// origin, as in production (where FastAPI serves the built app itself).
export default defineConfig({
  plugins: [react(), htmlLang(), mediapipeWasm()],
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
