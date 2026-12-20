function formatPublicationDate(value) {
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'Asia/Kolkata',
  }).format(new Date(value))
}

function formatUpdatedAt(value) {
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Kolkata',
  }).format(new Date(value))
}

function NoticeCard({ notice }) {
  return (
    <article className="overflow-hidden rounded-2xl border border-line bg-white shadow-[0_12px_35px_rgba(27,52,39,0.06)]">
      <div className="flex flex-col gap-5 border-b border-line px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-7 sm:py-6">
        <div className="flex items-start gap-3.5">
          <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-sage text-forest">
            <svg aria-hidden="true" className="size-5" fill="none" viewBox="0 0 24 24">
              <path
                d="M7 3.75h7l4 4v12.5H7a2 2 0 0 1-2-2v-12.5a2 2 0 0 1 2-2Z"
                stroke="currentColor"
                strokeLinejoin="round"
                strokeWidth="1.6"
              />
              <path d="M14 4v4h4M8 13h8M8 16h6" stroke="currentColor" strokeLinecap="round" strokeWidth="1.6" />
            </svg>
          </span>
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.13em] text-sage-dark">
              Issued by
            </p>
            <h3 className="mt-1 text-base font-semibold text-ink sm:text-lg">
              {notice.officeName}
            </h3>
          </div>
        </div>
        <span className="inline-flex w-fit items-center gap-2 rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800">
          <span className="size-1.5 rounded-full bg-emerald-600" />
          {notice.documentStatus}
        </span>
      </div>

      <div className="px-5 py-6 sm:px-7 sm:py-8">
        <div className="flex flex-col gap-5 md:flex-row md:items-start md:justify-between">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-[0.13em] text-forest">
              Latest notice
            </p>
            <h4 className="mt-2 text-xl font-semibold leading-snug tracking-tight text-ink sm:text-2xl">
              {notice.title}
            </h4>
            <p className="mt-3 text-sm leading-6 text-muted">{notice.description}</p>
          </div>
          <div className="grid min-w-48 grid-cols-2 gap-3 rounded-xl bg-cream p-4 md:min-w-52 md:grid-cols-1">
            <div>
              <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-sage-dark">
                Published
              </p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {formatPublicationDate(notice.publicationDate)}
              </p>
            </div>
            <div className="md:border-t md:border-line md:pt-3">
              <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-sage-dark">
                Document status
              </p>
              <p className="mt-1 text-sm font-semibold text-ink">{notice.documentStatus}</p>
            </div>
            <div className="col-span-2 border-t border-line pt-3 md:col-span-1">
              <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-sage-dark">
                Last updated
              </p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {formatUpdatedAt(notice.lastUpdatedAt || notice.publicationDate)}
              </p>
            </div>
          </div>
        </div>

        <div className="mt-7 flex flex-col gap-3 border-t border-line pt-5 sm:flex-row">
          <a
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-forest px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-forest-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
            href={notice.pdfUrl}
            rel="noreferrer"
            target="_blank"
          >
            <svg aria-hidden="true" className="size-4" fill="none" viewBox="0 0 24 24">
              <path
                d="M2.75 12s3.25-6 9.25-6 9.25 6 9.25 6-3.25 6-9.25 6-9.25-6-9.25-6Z"
                stroke="currentColor"
                strokeLinejoin="round"
                strokeWidth="1.7"
              />
              <circle cx="12" cy="12" r="2.5" stroke="currentColor" strokeWidth="1.7" />
            </svg>
            View PDF
          </a>
          <a
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-line bg-white px-5 py-2.5 text-sm font-semibold text-forest transition-colors hover:border-forest hover:bg-sage/50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
            download={notice.fileName}
            href={notice.downloadUrl || notice.pdfUrl}
          >
            <svg aria-hidden="true" className="size-4" fill="none" viewBox="0 0 24 24">
              <path
                d="M12 3.5v11m0 0 4-4m-4 4-4-4M5 16v3.25c0 .41.34.75.75.75h12.5a.75.75 0 0 0 .75-.75V16"
                stroke="currentColor"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="1.7"
              />
            </svg>
            Download PDF
          </a>
        </div>
      </div>
    </article>
  )
}

export default NoticeCard
