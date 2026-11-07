# Frontend

React + Vite + TypeScript. In development it runs on http://localhost:5173 and forwards `/api` to the
FastAPI backend on port 8000. In production FastAPI serves the built files (`npm run build` → `dist/`)
from the same domain.

```bash
npm install
npm run dev      # development server
npm test         # unit tests (vitest)
npm run build    # type-check and build into dist/
```

Colours, fonts and spacing come from `../design/tokens/tokens.css`. See `../CONVENTIONS.md`.
