function formatDate(value) {
  if (!value) {
    return '—'
  }
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Kolkata',
  }).format(new Date(value))
}

function actorName(id, currentUserId) {
  if (!id) {
    return '—'
  }
  return id === currentUserId ? 'You' : `${id.slice(0, 8)}…`
}

function StatusPill({ status }) {
  const styles = {
    published: 'bg-emerald-50 text-emerald-800',
    pending_review: 'bg-amber-50 text-amber-900',
    superseded: 'bg-slate-100 text-slate-700',
  }

  return (
    <span className={`inline-flex w-fit rounded-full px-2.5 py-1 text-xs font-semibold ${styles[status] || 'bg-slate-100 text-slate-700'}`}>
      {status.replaceAll('_', ' ')}
    </span>
  )
}

function PublicationHistory({
  history,
  loading,
  error,
  currentUserId,
  onRetry,
  onReview,
  onRestore,
  restoreError,
  restoringId,
}) {
  return (
    <section aria-labelledby="publication-history-title" className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.15em] text-sage-dark">
            Audit trail
          </p>
          <h2 className="mt-1 text-xl font-semibold text-ink" id="publication-history-title">
            Upload history
          </h2>
        </div>
        <button
          className="rounded-lg px-3 py-2 text-sm font-semibold text-forest hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest disabled:opacity-60"
          disabled={loading}
          onClick={onRetry}
          type="button"
        >
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {error && (
        <p
          aria-live="polite"
          className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
          role="alert"
        >
          {error}
        </p>
      )}
      {restoreError && (
        <p
          aria-live="polite"
          className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
          role="alert"
        >
          {restoreError}
        </p>
      )}

      <div className="rounded-2xl border border-line bg-white p-5 shadow-sm sm:p-6">
        <p className="text-xs font-semibold uppercase tracking-[0.12em] text-sage-dark">
          Current publication
        </p>
        {history?.current ? (
          <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <p className="break-words font-semibold text-ink">{history.current.title}</p>
              <p className="mt-1 text-sm text-muted">
                Published {formatDate(history.current.published_at)} · by{' '}
                {actorName(history.current.published_by, currentUserId)}
              </p>
            </div>
            <StatusPill status={history.current.status} />
          </div>
        ) : (
          <p className="mt-3 text-sm text-muted">
            {loading ? 'Loading publication status…' : 'No PDF is currently published.'}
          </p>
        )}
      </div>

      <div className="overflow-hidden rounded-2xl border border-line bg-white shadow-sm">
        <div className="border-b border-line px-5 py-4 sm:px-6">
          <h3 className="font-semibold text-ink">Previous versions and uploads</h3>
        </div>
        {loading && !history ? (
          <p className="px-5 py-8 text-sm text-muted sm:px-6">Loading upload history…</p>
        ) : history?.items?.length ? (
          <ul className="divide-y divide-line">
            {history.items.map((item) => (
              <li
                className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6"
                key={item.id}
              >
                <div className="min-w-0">
                  <p className="break-words text-sm font-semibold text-ink">{item.title}</p>
                  <p className="mt-1 break-all text-xs text-muted">
                    {item.original_filename} · Uploaded {formatDate(item.uploaded_at)} by{' '}
                    {actorName(item.uploaded_by, currentUserId)}
                  </p>
                  {item.reviewed_at && (
                    <p className="mt-1 text-xs text-muted">
                      Reviewed {formatDate(item.reviewed_at)} by{' '}
                      {actorName(item.reviewed_by, currentUserId)}
                    </p>
                  )}
                  {item.published_at && (
                    <p className="mt-1 text-xs text-muted">
                      Published {formatDate(item.published_at)} by{' '}
                      {actorName(item.published_by, currentUserId)}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  <StatusPill status={item.status} />
                  {item.status === 'pending_review' && (
                    <button
                      className="rounded-lg border border-line px-3 py-2 text-xs font-semibold text-forest hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
                      onClick={() => onReview(item)}
                      type="button"
                    >
                      Review
                    </button>
                  )}
                  {item.status === 'superseded' && (
                    <button
                      className="rounded-lg border border-line px-3 py-2 text-xs font-semibold text-forest hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest disabled:cursor-wait disabled:opacity-60"
                      disabled={Boolean(restoringId)}
                      onClick={() => onRestore(item)}
                      type="button"
                    >
                      {restoringId === item.id ? 'Reviewing…' : 'Review and restore'}
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="px-5 py-8 text-sm text-muted sm:px-6">
            {loading ? 'Loading upload history…' : 'No uploads have been staged yet.'}
          </p>
        )}
      </div>
    </section>
  )
}

export default PublicationHistory
