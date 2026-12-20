import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'
import PublicationHistory from '../components/PublicationHistory.jsx'
import PublicationReview from '../components/PublicationReview.jsx'
import { API_BASE_URL, ApiRequestError, requestApi } from '../lib/api.js'

const MAX_PDF_SIZE_BYTES = 10 * 1024 * 1024

function StaffDashboard() {
  const { expireSession, session, signOut, user } = useAuth()
  const [history, setHistory] = useState(null)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [historyError, setHistoryError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [file, setFile] = useState(null)
  const [title, setTitle] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [staged, setStaged] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [previewLoading, setPreviewLoading] = useState(false)
  const [reviewConfirmed, setReviewConfirmed] = useState(false)
  const [reviewError, setReviewError] = useState('')
  const [publishing, setPublishing] = useState(false)
  const [restoringId, setRestoringId] = useState('')
  const [restoreError, setRestoreError] = useState('')
  const [signingOut, setSigningOut] = useState(false)
  const [signOutError, setSignOutError] = useState('')
  const fileInput = useRef(null)
  const navigate = useNavigate()
  const accessToken = session?.access_token

  const refreshHistory = useCallback(() => {
    setHistoryLoading(true)
    setRefreshKey((current) => current + 1)
  }, [])

  useEffect(() => {
    if (!accessToken) {
      return undefined
    }

    let active = true

    async function loadHistory() {
      try {
        const result = await requestApi('/api/staff/publications', {
          headers: { Authorization: `Bearer ${accessToken}` },
        })
        if (active) {
          setHistory(result)
          setHistoryError('')
          setStaged((current) => {
            if (!current) {
              return null
            }
            const latest = result.items.find((item) => item.id === current.id)
            return latest?.status === 'pending_review' ? latest : null
          })
        }
      } catch (error) {
        if (active && error instanceof ApiRequestError && error.statusCode === 401) {
          try {
            await expireSession()
            navigate('/staff/login', { replace: true })
          } catch (sessionError) {
            if (active) {
              setHistoryError(`Your session ended, but local sign-out failed: ${sessionError.message}`)
            }
          }
        } else if (active) {
          setHistoryError(error.message)
        }
      } finally {
        if (active) {
          setHistoryLoading(false)
        }
      }
    }

    loadHistory()

    return () => {
      active = false
    }
  }, [accessToken, expireSession, navigate, refreshKey])

  function handleFileChange(event) {
    const selected = event.target.files?.[0] ?? null
    setFile(selected)
    setUploadError('')
    if (selected && !title.trim()) {
      setTitle(selected.name.replace(/\.pdf$/i, ''))
    }
  }

  async function handleUpload(event) {
    event.preventDefault()
    setUploadError('')

    if (!file) {
      setUploadError('Choose a PDF file to upload.')
      return
    }
    if (!file.name.toLowerCase().endsWith('.pdf') || file.type !== 'application/pdf') {
      setUploadError('Choose an existing PDF file.')
      return
    }
    if (file.size > MAX_PDF_SIZE_BYTES) {
      setUploadError('PDF files must be 10 MB or smaller.')
      return
    }
    if (!title.trim()) {
      setUploadError('Enter a title for this notice.')
      return
    }

    const formData = new FormData()
    formData.append('file', file)
    formData.append('title', title.trim())
    setUploading(true)

    try {
      const result = await requestApi('/api/staff/publications', {
        method: 'POST',
        headers: { Authorization: `Bearer ${accessToken}` },
        body: formData,
      })
      setStaged(result)
      setPreviewUrl('')
      setReviewConfirmed(false)
      setReviewError('')
      setFile(null)
      setTitle('')
      if (fileInput.current) {
        fileInput.current.value = ''
      }
    } catch (error) {
      setUploadError(error.message)
    } finally {
      setUploading(false)
      refreshHistory()
    }
  }

  async function handlePreview() {
    if (!staged) {
      return
    }
    setPreviewLoading(true)
    setReviewError('')
    try {
      const result = await requestApi(
        `/api/staff/publications/${encodeURIComponent(staged.id)}/preview`,
        { headers: { Authorization: `Bearer ${accessToken}` } },
      )
      setPreviewUrl(result.pdf_url)
    } catch (error) {
      setReviewError(error.message)
    } finally {
      setPreviewLoading(false)
    }
  }

  async function handlePublish() {
    if (!staged || !previewUrl || !reviewConfirmed) {
      return
    }
    setPublishing(true)
    setReviewError('')
    try {
      await requestApi(
        `/api/staff/publications/${encodeURIComponent(staged.id)}/review`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
      await requestApi(
        `/api/staff/publications/${encodeURIComponent(staged.id)}/publish`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
      setStaged(null)
      setPreviewUrl('')
      setReviewConfirmed(false)
      refreshHistory()
    } catch (error) {
      setReviewError(error.message)
      refreshHistory()
    } finally {
      setPublishing(false)
    }
  }

  async function handleRestore(publication) {
    const startReview = window.confirm(
      `Open "${publication.title}" for a fresh restore review?`,
    )
    if (!startReview) {
      return
    }

    setRestoreError('')
    setRestoringId(publication.id)
    try {
      const preview = await requestApi(
        `/api/staff/publications/${encodeURIComponent(publication.id)}/restore-review/preview`,
        { headers: { Authorization: `Bearer ${accessToken}` } },
      )
      window.open(preview.pdf_url, '_blank', 'noopener,noreferrer')
      const acknowledged = window.confirm(
        `After reviewing the PDF, acknowledge "${publication.title}" for restoration?`,
      )
      if (!acknowledged) {
        return
      }
      await requestApi(
        `/api/staff/publications/${encodeURIComponent(publication.id)}/restore-review`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
      await requestApi(
        `/api/staff/publications/${encodeURIComponent(publication.id)}/restore`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
    } catch (error) {
      setRestoreError(error.message)
    } finally {
      setRestoringId('')
      refreshHistory()
    }
  }

  async function handleSignOut() {
    setSignOutError('')
    setSigningOut(true)
    try {
      await signOut()
      navigate('/staff/login', { replace: true })
    } catch (error) {
      setSignOutError(error.message || 'Unable to end your session. Please try again.')
    } finally {
      setSigningOut(false)
    }
  }

  function reviewPendingPublication(publication) {
    setStaged(publication)
    setPreviewUrl('')
    setReviewConfirmed(false)
    setReviewError('')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="min-h-screen bg-cream text-ink">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5 sm:px-8 lg:px-10">
          <Link className="flex items-center gap-3" to="/">
            <span className="grid size-10 place-items-center rounded-xl bg-forest text-lg font-semibold text-white">
              K
            </span>
            <span>
              <span className="block text-base font-semibold leading-tight text-forest-dark">
                Kaithangu
              </span>
              <span className="mt-0.5 block text-[10px] font-medium uppercase tracking-[0.16em] text-muted">
                Staff portal
              </span>
            </span>
          </Link>
          <button
            className="rounded-lg border border-line px-3.5 py-2 text-sm font-semibold text-forest transition-colors hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest disabled:opacity-60"
            disabled={signingOut}
            onClick={handleSignOut}
            type="button"
          >
            {signingOut ? 'Signing out…' : 'Sign out'}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-8 px-5 py-9 sm:px-8 sm:py-12 lg:px-10">
        <section className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.15em] text-forest">
              Authorised staff
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              Staff dashboard
            </h1>
            <p className="mt-2 text-sm text-muted">
              Signed in as {user?.email}. Uploads stay private until you review and publish them.
            </p>
          </div>
          <span className="w-fit rounded-full bg-sage px-3 py-1.5 text-xs font-semibold text-forest">
            One MVD office
          </span>
        </section>

        {signOutError && (
          <p
            aria-live="polite"
            className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
            role="alert"
          >
            {signOutError}
          </p>
        )}

        {staged && (
          <PublicationReview
            error={reviewError}
            onPreview={handlePreview}
            onPublish={handlePublish}
            onReviewConfirmed={setReviewConfirmed}
            previewLoading={previewLoading}
            previewUrl={previewUrl}
            publication={staged}
            publishing={publishing}
            reviewConfirmed={reviewConfirmed}
          />
        )}

        <section
          aria-labelledby="upload-title"
          className="rounded-2xl border border-line bg-white p-5 shadow-sm sm:p-7"
        >
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.15em] text-sage-dark">
              New version
            </p>
            <h2 className="mt-1 text-xl font-semibold text-ink" id="upload-title">
              Upload a PDF notice
            </h2>
            <p className="mt-2 text-sm leading-6 text-muted">
              Choose an existing PDF. The server validates and stores it privately before it can be published.
            </p>
          </div>

          <form className="mt-5 grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] md:items-end" onSubmit={handleUpload}>
            <div>
              <label className="mb-1.5 block text-sm font-medium text-ink" htmlFor="notice-title">
                Notice title
              </label>
              <input
                className="min-h-11 w-full rounded-lg border border-line px-3.5 text-sm text-ink outline-none focus:border-forest focus:ring-2 focus:ring-forest/15"
                id="notice-title"
                maxLength={160}
                onChange={(event) => setTitle(event.target.value)}
                required
                value={title}
              />
            </div>
            <div>
              <label className="mb-1.5 block text-sm font-medium text-ink" htmlFor="notice-pdf">
                Select PDF · up to 10 MB
              </label>
              <input
                accept=".pdf,application/pdf"
                className="block min-h-11 w-full rounded-lg border border-line bg-white px-2 py-2 text-sm text-muted file:mr-3 file:rounded-md file:border-0 file:bg-sage file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-forest focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
                id="notice-pdf"
                onChange={handleFileChange}
                ref={fileInput}
                required
                type="file"
              />
            </div>
            <button
              className="inline-flex min-h-11 items-center justify-center rounded-lg bg-forest px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-forest-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest disabled:cursor-wait disabled:opacity-60"
              disabled={uploading}
              type="submit"
            >
              {uploading ? 'Validating and uploading…' : 'Upload for review'}
            </button>
          </form>

          {uploadError && (
            <p
              aria-live="polite"
              className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
              role="alert"
            >
              {uploadError}
            </p>
          )}
          <p className="mt-3 text-xs leading-5 text-muted">
            Browser checks are for convenience only. The backend validates every uploaded file.
          </p>
          <p className="mt-1 break-all text-xs text-muted">Publication API: {API_BASE_URL}</p>
        </section>

        <PublicationHistory
          currentUserId={user?.id}
          error={historyError}
          history={history}
          loading={historyLoading}
          onRetry={refreshHistory}
          onReview={reviewPendingPublication}
          onRestore={handleRestore}
          restoreError={restoreError}
          restoringId={restoringId}
        />
      </main>
    </div>
  )
}

export default StaffDashboard
