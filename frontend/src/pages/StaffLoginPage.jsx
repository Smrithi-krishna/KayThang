import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'
import { StaffAccessError, isAuthorizedStaff } from '../auth/staffAccess.js'

function getLoginErrorMessage(error) {
  if (error instanceof StaffAccessError) {
    return error.message
  }

  if (error.message?.toLowerCase().includes('invalid login credentials')) {
    return 'Email or password is incorrect.'
  }

  if (error.name === 'AuthRetryableFetchError' || error instanceof TypeError) {
    return 'Could not reach Supabase. Check your connection and try again.'
  }

  return 'Unable to sign in right now. Please try again.'
}

function StaffLoginPage() {
  const { configured, initializationError, loading, sessionExpired, signIn, user } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    if (!loading && user && isAuthorizedStaff(user)) {
      navigate('/staff', { replace: true })
    }
  }, [loading, navigate, user])

  async function handleSubmit(event) {
    event.preventDefault()
    setFormError('')
    setSubmitting(true)

    try {
      await signIn(email, password)
      const requestedPath = location.state?.from?.pathname
      navigate(requestedPath?.startsWith('/staff/') ? requestedPath : '/staff', {
        replace: true,
      })
    } catch (error) {
      setFormError(getLoginErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen flex-col bg-cream">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-3.5 sm:px-8 lg:px-10">
          <Link
            aria-label="Return to Kaithangu public notices"
            className="flex items-center gap-3 rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-forest"
            to="/"
          >
            <span className="grid size-10 place-items-center rounded-xl bg-forest text-lg font-semibold text-white">
              K
            </span>
            <span>
              <span className="block text-base font-semibold leading-tight tracking-tight text-forest-dark">
                Kaithangu
              </span>
              <span className="mt-0.5 block text-[10px] font-medium uppercase tracking-[0.16em] text-muted">
                MVD Digital Notice Board
              </span>
            </span>
          </Link>
          <Link className="text-sm font-medium text-forest hover:underline" to="/">
            Public notices
          </Link>
        </div>
      </header>

      <div className="mx-auto flex w-full max-w-6xl flex-1 items-center justify-center px-5 py-10 sm:px-8">
        <section
          aria-labelledby="staff-login-title"
          className="w-full max-w-md rounded-2xl border border-line bg-white p-6 shadow-[0_16px_48px_rgba(27,52,39,0.08)] sm:p-9"
        >
          <div className="mb-7">
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-forest">
              Authorised staff
            </p>
            <h1
              className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl"
              id="staff-login-title"
            >
              Staff sign in
            </h1>
            <p className="mt-2 text-sm leading-6 text-muted">
              Sign in with an account provisioned for Kaithangu staff.
            </p>
          </div>

          {!configured ? (
            <div
              aria-live="polite"
              className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-950"
              role="status"
            >
              <h2 className="font-semibold">Supabase configuration is missing</h2>
              <p className="mt-1">
                Set <code>VITE_SUPABASE_URL</code> and either{' '}
                <code>VITE_SUPABASE_PUBLISHABLE_KEY</code> or{' '}
                <code>VITE_SUPABASE_ANON_KEY</code> in <code>frontend/.env.local</code>, then restart Vite.
              </p>
            </div>
          ) : (
            <>
              {sessionExpired && (
                <p
                  aria-live="polite"
                  className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-3 text-sm text-amber-950"
                  role="status"
                >
                  Your staff session expired. Please sign in again.
                </p>
              )}
              {initializationError && (
                <p
                  aria-live="polite"
                  className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
                  role="alert"
                >
                  {initializationError}
                </p>
              )}
              {user && !isAuthorizedStaff(user) && (
                <p
                  aria-live="polite"
                  className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-3 text-sm text-amber-950"
                  role="status"
                >
                  This signed-in account is not authorised for staff access.
                </p>
              )}
              {formError && (
                <p
                  aria-live="polite"
                  className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
                  role="alert"
                >
                  {formError}
                </p>
              )}

              <form className="space-y-4" onSubmit={handleSubmit}>
                <div>
                  <label className="mb-1.5 block text-sm font-medium text-ink" htmlFor="email">
                    Work email
                  </label>
                  <input
                    autoComplete="username"
                    className="min-h-11 w-full rounded-lg border border-line bg-white px-3.5 text-base text-ink outline-none transition focus:border-forest focus:ring-2 focus:ring-forest/15"
                    disabled={submitting}
                    id="email"
                    onChange={(event) => setEmail(event.target.value)}
                    required
                    type="email"
                    value={email}
                  />
                </div>
                <div>
                  <label className="mb-1.5 block text-sm font-medium text-ink" htmlFor="password">
                    Password
                  </label>
                  <input
                    autoComplete="current-password"
                    className="min-h-11 w-full rounded-lg border border-line bg-white px-3.5 text-base text-ink outline-none transition focus:border-forest focus:ring-2 focus:ring-forest/15"
                    disabled={submitting}
                    id="password"
                    onChange={(event) => setPassword(event.target.value)}
                    required
                    type="password"
                    value={password}
                  />
                </div>
                <button
                  className="mt-2 inline-flex min-h-11 w-full items-center justify-center rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-forest-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest disabled:cursor-wait disabled:opacity-70"
                  disabled={submitting || loading}
                  type="submit"
                >
                  {submitting ? 'Signing in…' : 'Sign in'}
                </button>
              </form>

              <p className="mt-5 text-center text-xs leading-5 text-muted">
                Staff accounts are provisioned by MVD administrators. Public registration is not available.
              </p>
            </>
          )}
        </section>
      </div>

      <footer className="px-5 py-4 text-center text-xs text-muted">
        Kaithangu · MVD Digital Notice Board
      </footer>
    </main>
  )
}

export default StaffLoginPage
