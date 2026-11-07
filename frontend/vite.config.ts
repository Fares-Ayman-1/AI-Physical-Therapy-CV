/// <reference types="vitest/config" />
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

// In development the app runs on :5173 and /api is forwarded to FastAPI on :8000, so the browser sees one
// origin, as in production (where FastAPI serves the built app itself).
export default defineConfig({
  plugins: [react(), htmlLang()],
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
