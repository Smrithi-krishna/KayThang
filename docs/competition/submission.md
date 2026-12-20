# Kaithangu — One permanent link to the latest MVD notice

## Abstract

Kaithangu is a prototype MVD Digital Notice Board for making an office’s latest approved daily candidate-list PDF easier to reach. A permanent QR code opens the public notice webpage—not a PDF or temporary storage link—so a new publication can replace the current one without changing the printed QR. Authorized staff can stage an existing PDF, review a private preview, publish it, and restore an earlier version. The prototype uses Supabase Auth, PostgreSQL, and private Storage behind a FastAPI API, with a React/Vite public and staff interface. It does not generate candidate lists or determine whether a document is safe to publish. The current evidence is limited to local automated tests and browser checks; no government deployment, real candidate data, or user-impact study is claimed.

## Problem statement

The project addresses a practical access problem: people who need the latest daily MVD candidate list may have to locate a notice among changing printed or shared documents. Reprinting or redistributing a different direct PDF link for every update can make it harder to know which copy is current.

This problem framing is the project brief, not the result of interviews, a field study, or measured user feedback. No claim is made about the number of people affected or time saved.

## Proposed solution

Kaithangu gives a single office a stable public webpage and QR destination. The office uploads an **existing, department-approved PDF**; the backend validates it and stores it privately. Staff review a private preview before publication. The public page requests the latest publication metadata without caching it and receives short-lived signed links for viewing and downloading the current PDF.

The QR URL is configured separately from publication records. Replacing the current PDF therefore does not require regenerating the QR image. Staff history retains previous versions and includes a restore workflow.

**Important boundary:** Kaithangu does not create, schedule, classify, redact, or fact-check candidate lists. The PDF becomes publicly accessible by design. Only information explicitly approved for public release may be used.

## System architecture

```mermaid
flowchart LR
    Visitor[Public visitor / phone camera] -->|Scan stable QR| Page[Public notice webpage]
    Page -->|React/Vite static assets| CF[Cloudflare Pages target]
    Page -->|GET latest metadata, no-store| API[FastAPI API]
    API -->|Read latest published row| DB[(Supabase PostgreSQL)]
    API -->|Create 5-minute signed view/download links| Storage[(Private Supabase Storage)]
    Visitor -->|Open or download signed PDF| Storage
    API -->|QR destination from PUBLIC_NOTICE_URL| QR[Printable 300 dpi QR PNG]

    Staff[Authorized staff] -->|Sign in with public Supabase key| Auth[Supabase Auth]
    Staff -->|Bearer token + PDF upload| API
    API -->|Verify token and staff app_metadata| Auth
    API -->|Validate PDF, upload privately, insert pending metadata| Storage
    API -->|Review/publish/restore RPC| DB
    Staff -->|Private preview and confirm| API
```

The diagram describes implemented application paths and the proposed deployment configuration. Cloudflare, Render, and Supabase have not been deployed or integration-tested for this project. The diagram file is also available as [architecture.mmd](architecture.mmd).

## Technology stack and why it is used

| Technology | Implemented role |
|---|---|
| React, Vite, React Router | Public notice page and staff portal in a frontend that can run independently from the API. |
| Tailwind CSS | Responsive styling used across public and staff pages. |
| FastAPI and Uvicorn | Backend endpoints for health/readiness, public publication metadata, QR generation, and protected staff publication operations. |
| Supabase Auth | Password sign-in for pre-provisioned accounts; backend checks the user and staff app metadata. |
| Supabase PostgreSQL | Publication metadata, status transitions, staff attribution, uniqueness constraints, and publication/restore functions. |
| Supabase Storage | Private PDF bucket; public access is provided through short-lived signed links. |
| pypdf and SHA-256 | Strict PDF parsing and content hashing/duplicate detection during upload. |
| Python `qrcode` and Pillow | Stable destination QR image, including a downloadable PNG rendered at 300 dpi. |
| Cloudflare Pages and Render | Documented targets for static frontend and API hosting; configuration is manual and has not been deployed. |

These are the technologies present in the implementation. No benchmark or comparative study was performed to claim that they outperform alternatives.

## Key features and security measures

- Public page displays the office, current publication date, last-updated timestamp, and document status, with loading, empty, and error states.
- View and download use signed links generated from the private Storage bucket. Link lifetime defaults to 300 seconds.
- Latest-publication and QR configuration responses include no-cache headers.
- QR destination is the configured public webpage, independent of which publication is current; the QR PNG is downloadable.
- Staff sign-in has no registration page. Missing Supabase frontend configuration is shown as a setup message.
- Backend validates bearer tokens with Supabase and checks server-side `app_metadata.staff`; hiding a frontend route is not the security boundary.
- Backend enforces a 10 MiB limit, `.pdf` filename, `application/pdf` media type, PDF markers, strict PDF parsing, and rejection of encrypted PDFs.
- Uploads go to a private bucket and enter `pending_review`; a review and publish operation is required before a notice becomes current.
- Database constraints/functions maintain one current publication and retain superseded versions. A previous version can be restored.
- CORS is configured from explicit origins; production frontend builds require HTTPS API/Supabase origins. The service-role key belongs only in backend environment settings.

These controls do not replace document review or departmental authorization. MFA enforcement, malware scanning, DLP/redaction, rate limiting, independent two-person approval, emergency unpublish, and live security monitoring are not established by this prototype.

## Testing methodology and actual results

### Executed checks

- Backend: `python -m pytest -q` — **47 passed**, with one Starlette/httpx deprecation warning. The suite uses FastAPI's test client, generated synthetic PDF fixtures, and mocked Supabase clients.
- Frontend: `npm run lint` — **passed**.
- Frontend: `npm run build` with HTTPS placeholder URLs and a placeholder public key — **passed**, 85 modules transformed.
- Frontend dependency check: `npm audit --audit-level=low` — **0 vulnerabilities**.
- Python environment check: `pip check` — **No broken requirements found**.
- Browser smoke checks at 320 px and 390 px — no horizontal overflow observed on the checked pages. The local staff sign-in showed the expected missing-Supabase setup message when no credentials were configured.

Tests cover malformed/truncated PDFs, size limits, missing/expired/non-staff tokens, duplicate uploads, storage/database failures, publication failure preserving the current version, restoration, concurrent mocked visitor requests and distinct staged uploads, metadata cache headers, and QR destination stability.

### Not demonstrated

The Supabase migrations were inspected but not run against PostgreSQL. There was no live Supabase Auth, Storage, database, Render, or Cloudflare test; no end-to-end account login/publication test; no browser camera scan of a printed QR; no crash-recovery or disaster-restore rehearsal; and no k6/load, screen-reader, formal WCAG, or independent penetration test. The tests do not establish production reliability or security.

## Deployment overview and prototype limitations

The repository describes a manual deployment path: Cloudflare Pages for the static frontend, Render for FastAPI, and a dedicated Supabase project for Auth/PostgreSQL/private Storage. Render automatic deployment is disabled in the blueprint. Production environment values and the Supabase migrations must be set/applied manually.

There is **no live deployment**. Domain ownership, DNS/TLS, region, data residency, procurement, department approval, monitoring, backups, and support arrangements are unverified. Database backups do not include PDF Storage objects; separate object backup and a restore drill are required. The public API returns signed links, which expire, and the application does not enforce separate uploader/reviewer identities.

For local development only, omitting `VITE_API_URL` displays fictional mock content. That content is labelled as a demonstration and is not an MVD publication. The QR section remains unavailable until the backend and `PUBLIC_NOTICE_URL` are configured.

## Social impact and future scope

The intended social benefit is simpler access to the latest **authorized public** office notice through one stable printed QR. This is an intended benefit, not a measured outcome. The physical notice board should remain available as an independent access route and operational fallback.

Possible future work, subject to department approval:

- a department-authorized source/feed for daily lists, with explicit provenance and publication scheduling;
- distinct uploader and approver roles, MFA/account lifecycle controls, and auditable emergency withdrawal;
- approved localization and a formal accessibility acceptance process;
- automated, encrypted backups of both metadata and PDF objects, monitored recovery targets, and tested incident procedures;
- approved multi-office support and operational reporting.

None of these future items should be presented as implemented.
