import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from './useAuth.js'
import { isAuthorizedStaff } from './staffAccess.js'

function RequireStaff() {
  const { user, loading, configured } = useAuth()
  const location = useLocation()

  if (!configured) {
    return <Navigate replace to="/staff/login" />
  }

  if (loading) {
    return (
      <main
        aria-label="Checking staff session"
        className="grid min-h-screen place-items-center bg-cream px-5"
        role="status"
      >
        <span className="text-sm font-medium text-muted">Checking staff session…</span>
      </main>
    )
  }

  if (!user || !isAuthorizedStaff(user)) {
    return (
      <Navigate
        replace
        state={{ from: location }}
        to="/staff/login"
      />
    )
  }

  return <Outlet />
}

export default RequireStaff
