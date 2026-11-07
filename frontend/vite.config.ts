/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the app runs on :5173 and /api is forwarded to FastAPI on :8000, so the browser sees one
// origin, as in production (where FastAPI serves the built app itself).
export default defineConfig({
  plugins: [react()],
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
