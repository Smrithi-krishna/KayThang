function formatDate(value) {
  if (!value) {
    return 'Not published'
  }
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Kolkata',
  }).format(new Date(value))
}

function formatFileSize(value) {
  if (value < 1024 * 1024) {
    return `${Math.ceil(value / 1024)} KB`
  }
  return `${(value / (1024 * 1024)).toFixed(1)} MB`
}

function PublicationReview({
  publication,
  previewUrl,
  previewLoading,
  reviewConfirmed,
  publishing,
  error,
  onPreview,
  onReviewConfirmed,
  onPublish,
}) {
  return (
    <section
      aria-labelledby="publication-review-title"
      className="rounded-2xl border border-gold/40 bg-white p-5 shadow-sm sm:p-7"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.15em] text-gold">
            Review required
          </p>
          <h2 className="mt-1 text-xl font-semibold text-ink" id="publication-review-title">
            Review before publishing
          </h2>
        </div>
        <span className="w-fit rounded-full bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900">
          Awaiting review
        </span>
      </div>

      <dl className="mt-5 grid gap-4 rounded-xl bg-cream p-4 sm:grid-cols-2">
        <div>
          <dt className="text-xs font-medium uppercase tracking-wide text-muted">Notice title</dt>
          <dd className="mt-1 break-words text-sm font-semibold text-ink">{publication.title}</dd>
        </div>
        <div>
          <dt className="text-xs font-medium uppercase tracking-wide text-muted">PDF file</dt>
          <dd className="mt-1 break-all text-sm font-semibold text-ink">
            {publication.original_filename} · {formatFileSize(publication.file_size)}
          </dd>
        </div>
        <div>
          <dt className="text-xs font-medium uppercase tracking-wide text-muted">Uploaded</dt>
          <dd className="mt-1 text-sm text-ink">{formatDate(publication.uploaded_at)}</dd>
        </div>
        <div>
          <dt className="text-xs font-medium uppercase tracking-wide text-muted">Status</dt>
          <dd className="mt-1 text-sm font-semibold capitalize text-ink">
            {publication.status.replaceAll('_', ' ')}
          </dd>
        </div>
      </dl>

      <div className="mt-5 flex flex-col gap-4">
        {previewUrl ? (
          <a
            className="w-fit rounded-lg border border-line px-4 py-2.5 text-sm font-semibold text-forest hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
            href={previewUrl}
            rel="noreferrer"
            target="_blank"
          >
            Open private PDF preview
          </a>
        ) : (
          <button
            className="w-fit rounded-lg border border-line px-4 py-2.5 text-sm font-semibold text-forest hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest disabled:opacity-60"
            disabled={previewLoading}
            onClick={onPreview}
            type="button"
          >
            {previewLoading ? 'Preparing preview…' : 'Prepare private PDF preview'}
          </button>
        )}

        <label className="flex items-start gap-3 text-sm leading-5 text-ink">
          <input
            checked={reviewConfirmed}
            className="mt-0.5 size-4 accent-forest"
            onChange={(event) => onReviewConfirmed(event.target.checked)}
            type="checkbox"
          />
          <span>I have reviewed the selected PDF and confirm it is ready for public release.</span>
        </label>

        {error && (
          <p
            aria-live="polite"
            className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
            role="alert"
          >
            {error}
          </p>
        )}

        <button
          className="inline-flex min-h-11 w-full items-center justify-center rounded-lg bg-forest px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-forest-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest disabled:cursor-not-allowed disabled:opacity-50 sm:w-fit"
          disabled={!previewUrl || !reviewConfirmed || publishing}
          onClick={onPublish}
          type="button"
        >
          {publishing ? 'Publishing…' : 'Publish this notice'}
        </button>
        <p className="text-xs leading-5 text-muted">
          The current publication stays live unless this upload and publication complete successfully.
        </p>
      </div>
    </section>
  )
}

export default PublicationReview
