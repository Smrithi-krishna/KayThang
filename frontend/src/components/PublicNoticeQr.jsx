import { API_BASE_URL } from '../lib/api.js'

function PublicNoticeQr({ status, info, error, onRetry, onImageError }) {
  return (
    <section
      aria-labelledby="public-notice-qr-title"
      className="mt-8 rounded-2xl border border-line bg-white p-5 shadow-sm sm:p-7"
    >
      <div className="max-w-2xl">
        <p className="text-xs font-semibold uppercase tracking-[0.15em] text-sage-dark">
          Permanent public link
        </p>
        <h2 className="mt-1 text-xl font-semibold text-ink" id="public-notice-qr-title">
          Share the notice board
        </h2>
        <p className="mt-2 text-sm leading-6 text-muted">
          This QR opens the Kaithangu notice webpage, not a document file. New publications appear at the same link.
        </p>
      </div>

      {status === 'ready' && info && (
        <div className="mt-5 flex flex-col gap-5 sm:flex-row sm:items-center">
          <div className="grid size-48 shrink-0 place-items-center rounded-xl border border-line bg-white p-2">
            <img
              alt="QR code for the Kaithangu public notice webpage"
              className="size-full object-contain"
              onError={() => onImageError('The QR image could not be loaded. Please try again.')}
              src={`${API_BASE_URL}${info.image_url}`}
            />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-ink">Scan to open the public notice board</p>
            <p className="mt-2 break-all rounded-lg bg-cream px-3 py-2 font-mono text-xs leading-5 text-muted">
              {info.public_url}
            </p>
            <a
              className="mt-4 inline-flex min-h-11 items-center justify-center rounded-lg bg-forest px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-forest-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
              download="kaithangu-notice-board-qr.png"
              href={`${API_BASE_URL}${info.download_url}`}
            >
              Download print-ready QR (PNG, 300 dpi)
            </a>
          </div>
        </div>
      )}

      {status === 'loading' && (
        <p aria-live="polite" className="mt-5 text-sm text-muted" role="status">
          Loading the public notice QR code…
        </p>
      )}

      {status === 'disabled' && (
        <p className="mt-5 rounded-lg bg-cream px-4 py-3 text-sm text-muted">
          The QR code is available after connecting the public page to the backend and setting the backend
          {' '}<code className="font-mono text-xs">PUBLIC_NOTICE_URL</code>.
        </p>
      )}

      {status === 'error' && (
        <div aria-live="polite" className="mt-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3" role="alert">
          <p className="text-sm text-red-800">{error}</p>
          <button
            className="mt-2 rounded-md px-2 py-1 text-sm font-semibold text-forest hover:bg-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
            onClick={onRetry}
            type="button"
          >
            Try again
          </button>
        </div>
      )}
    </section>
  )
}

export default PublicNoticeQr
