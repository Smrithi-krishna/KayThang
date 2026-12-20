export function LoadingState() {
  return (
    <div
      aria-label="Loading notices"
      aria-live="polite"
      className="animate-pulse rounded-2xl border border-line bg-white p-6 sm:p-8"
      role="status"
    >
      <div className="h-4 w-28 rounded bg-sage" />
      <div className="mt-5 h-7 max-w-md rounded bg-sage" />
      <div className="mt-3 h-4 max-w-xl rounded bg-cream" />
      <div className="mt-8 h-11 w-36 rounded-lg bg-sage" />
      <span className="sr-only">Loading the latest public notice…</span>
    </div>
  )
}

export function EmptyState({ officeName }) {
  return (
    <div className="rounded-2xl border border-dashed border-sage-dark/40 bg-white px-5 py-12 text-center sm:px-8">
      <span className="mx-auto grid size-14 place-items-center rounded-2xl bg-sage text-forest">
        <svg aria-hidden="true" className="size-7" fill="none" viewBox="0 0 24 24">
          <path
            d="M7 3.75h7l4 4v12.5H7a2 2 0 0 1-2-2v-12.5a2 2 0 0 1 2-2Z"
            stroke="currentColor"
            strokeLinejoin="round"
            strokeWidth="1.6"
          />
          <path d="M14 4v4h4M8 13h8M8 16h5" stroke="currentColor" strokeLinecap="round" strokeWidth="1.6" />
        </svg>
      </span>
      <p className="mt-5 text-xs font-semibold uppercase tracking-[0.14em] text-forest">
        {officeName}
      </p>
      <h3 className="mt-2 text-lg font-semibold text-ink">No public notices yet</h3>
      <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-muted">
        When this office publishes a notice PDF, it will appear here with its publication date and document status.
      </p>
    </div>
  )
}

export function ErrorState({ onRetry }) {
  return (
    <div
      aria-live="polite"
      className="rounded-2xl border border-red-200 bg-white px-5 py-10 text-center sm:px-8"
      role="alert"
    >
      <span className="mx-auto grid size-12 place-items-center rounded-full bg-red-50 text-red-700">
        <svg aria-hidden="true" className="size-6" fill="none" viewBox="0 0 24 24">
          <path
            d="M12 8v4m0 4h.01M10.3 3.9 2.8 17a2 2 0 0 0 1.74 3h14.92a2 2 0 0 0 1.74-3l-7.5-13.1a2 2 0 0 0-3.4 0Z"
            stroke="currentColor"
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth="1.7"
          />
        </svg>
      </span>
      <h3 className="mt-4 text-lg font-semibold text-ink">Notices couldn’t be loaded</h3>
      <p className="mt-2 text-sm text-muted">Please try again in a moment.</p>
      <button
        className="mt-5 rounded-lg border border-line px-4 py-2 text-sm font-semibold text-forest hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
        onClick={onRetry}
        type="button"
      >
        Try again
      </button>
    </div>
  )
}
