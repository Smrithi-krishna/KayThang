import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import PublicNoticePage from './pages/PublicNoticePage.jsx'

const StaffPortal = lazy(() => import('./StaffPortal.jsx'))

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<PublicNoticePage />} path="/" />
        <Route
          element={(
            <Suspense
              fallback={(
                <main aria-busy="true" className="min-h-screen bg-cream px-5 py-12 text-center text-muted">
                  <p role="status">Loading staff portal…</p>
                </main>
              )}
            >
              <StaffPortal />
            </Suspense>
          )}
          path="/staff/*"
        />
        <Route element={<Navigate replace to="/" />} path="*" />
      </Routes>
    </BrowserRouter>
  )
}

export default App
