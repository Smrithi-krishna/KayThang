import { useEffect, useState } from 'react'
import BrandHeader from '../components/BrandHeader.jsx'
import NoticeCard from '../components/NoticeCard.jsx'
import { EmptyState, ErrorState, LoadingState } from '../components/NoticeStates.jsx'
import PublicNoticeQr from '../components/PublicNoticeQr.jsx'
import { hasConfiguredApiUrl, requestApi } from '../lib/api.js'
import { getMockNotices, mockOffice } from '../data/mockNotices.js'

function PublicNoticePage() {
  const [loadKey, setLoadKey] = useState(0)
  const [notices, setNotices] = useState(null)
  const [hasError, setHasError] = useState(false)
  const [officeName, setOfficeName] = useState(mockOffice.name)
  const [qrLoadKey, setQrLoadKey] = useState(0)
  const [qrStatus, setQrStatus] = useState(hasConfiguredApiUrl ? 'loading' : 'disabled')
  const [qrInfo, setQrInfo] = useState(null)
  const [qrError, setQrError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadNotices() {
      setNotices(null)
      setHasError(false)

      try {
        if (!hasConfiguredApiUrl) {
          const mockData = await getMockNotices()
          if (!cancelled) {
            setOfficeName(mockOffice.name)
            setNotices(mockData)
          }
          return
        }

        const result = await requestApi('/api/publications/latest', { cache: 'no-store' })
        if (!cancelled) {
          setOfficeName(result.office_name)
          const publication = result.publication
          setNotices(
            publication
              ? [
                  {
                    id: publication.id,
                    officeName: publication.office_name,
                    title: publication.title,
                    description: `Published by ${publication.office_name}.`,
                    publicationDate: publication.published_at,
                    lastUpdatedAt: publication.last_updated_at,
                    documentStatus: publication.document_status,
                    pdfUrl: publication.pdf_url,
                    downloadUrl: publication.pdf_download_url,
                    fileName: publication.original_filename,
                  },
                ]
              : [],
          )
        }
      } catch {
        if (!cancelled) {
          setHasError(true)
        }
      }
    }

    loadNotices()

    return () => {
      cancelled = true
    }
  }, [loadKey])

  useEffect(() => {
    if (!hasConfiguredApiUrl) {
      return undefined
    }

    let cancelled = false

    async function loadQrConfiguration() {
      try {
        const result = await requestApi('/api/public/qr', { cache: 'no-store' })
        if (!cancelled) {
          setQrInfo(result)
          setQrError('')
          setQrStatus('ready')
        }
      } catch (error) {
        if (!cancelled) {
          setQrInfo(null)
          setQrError(error.message)
          setQrStatus('error')
        }
      }
    }

    loadQrConfiguration()

    return () => {
      cancelled = true
    }
  }, [qrLoadKey])

  function retryQrConfiguration() {
    setQrStatus('loading')
    setQrLoadKey((current) => current + 1)
  }

  function handleQrImageError(message) {
    setQrInfo(null)
    setQrError(message)
    setQrStatus('error')
  }

  const latestNotice = notices?.[0]

  return (
    <div className="min-h-screen bg-cream text-ink">
      <BrandHeader />

      <main className="mx-auto w-full max-w-6xl px-5 pb-12 pt-9 sm:px-8 sm:pt-14 lg:px-10 lg:pt-16">
        <section className="mb-9 flex flex-col gap-5 sm:mb-12 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="mb-3 text-xs font-semibold uppercase tracking-[0.17em] text-forest">
              Public information, in one place
            </p>
            <h1 className="max-w-3xl text-3xl font-semibold leading-tight tracking-tight text-ink sm:text-4xl lg:text-5xl">
              MVD Digital Notice Board
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-muted sm:text-base">
              Browse the latest public notices from your Motor Vehicles Department office.
            </p>
          </div>
          <span className="inline-flex w-fit items-center gap-2 rounded-full border border-line bg-white px-3.5 py-2 text-xs font-medium text-muted shadow-sm">
            <span className="size-2 rounded-full bg-forest" />
            Public access
          </span>
        </section>

        <section aria-labelledby="latest-notice-title">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-xs font-medium uppercase tracking-[0.14em] text-sage-dark">
                Notice board
              </p>
              <h2 id="latest-notice-title" className="mt-1 text-xl font-semibold text-ink">
                Latest publication
              </h2>
            </div>
            <span className="rounded-md bg-sage px-3 py-1.5 text-xs font-medium text-forest">
              {officeName}
            </span>
          </div>

          {hasError ? (
            <ErrorState onRetry={() => setLoadKey((current) => current + 1)} />
          ) : notices === null ? (
            <LoadingState />
          ) : latestNotice ? (
            <NoticeCard notice={latestNotice} />
          ) : (
            <EmptyState officeName={officeName} />
          )}
        </section>

        <PublicNoticeQr
          error={qrError}
          info={qrInfo}
          onImageError={handleQrImageError}
          onRetry={retryQrConfiguration}
          status={qrStatus}
        />

        <p className="mt-7 text-center text-xs leading-5 text-muted">
          {hasConfiguredApiUrl
            ? 'Publications are provided by the MVD Digital Notice Board.'
            : 'This page uses fictional demonstration data. Sample documents are not official MVD publications.'}
        </p>
      </main>

      <footer className="border-t border-line bg-white/70">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-5 py-5 text-xs text-muted sm:flex-row sm:items-center sm:justify-between sm:px-8 lg:px-10">
          <span className="font-medium text-forest">Kaithangu</span>
          <span>MVD Digital Notice Board · Public information for everyone</span>
        </div>
      </footer>
    </div>
  )
}

export default PublicNoticePage
