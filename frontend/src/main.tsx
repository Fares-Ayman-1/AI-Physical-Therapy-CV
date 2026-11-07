import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router-dom'

import { ApiError } from './api/client'
import { AuthProvider } from './auth/AuthProvider'
import './components/components.css'
import { langFromPath, preferredLang } from './i18n/config'
import { setupI18n } from './i18n/i18n'
import './index.css'
import './pages/pages.css'
import { router } from './router'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Retry server and network trouble, never "not found" or "not allowed".
      retry: (failures, error) => failures < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
})

async function start() {
  // The page language is known before the first paint: from the URL, else the visitor's preference.
  await setupI18n(langFromPath(window.location.pathname) ?? preferredLang())
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <RouterProvider router={router} />
        </AuthProvider>
      </QueryClientProvider>
    </StrictMode>,
  )
}

void start()
