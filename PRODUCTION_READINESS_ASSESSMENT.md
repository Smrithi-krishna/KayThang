# Kaithangu Production-Readiness Assessment

**Assessment date:** 2026-12-20  
**Scope:** Proposed single-office MVD pilot using React/Vite, FastAPI, Supabase Auth/PostgreSQL/Storage, Render, and Cloudflare Pages.  
**Decision:** **Not ready for publication of real MVD notices or personal/candidate information.** The code is suitable for continued isolated, synthetic-data testing. This assessment is not government approval, a legal opinion, or a penetration test.

No application, security, or infrastructure settings were changed for this assessment. This report is the only new project deliverable.

## Executive summary

The project has a coherent prototype workflow: server-verified Supabase staff tokens, an `app_metadata.staff` authorization check, private-bucket checks, PDF size/signature/structure validation, review-before-publish UI, database publication functions, previous-version restore, no-cache metadata/QR responses, and a stable configurable QR destination. The deployment blueprint is manual and keeps the service-role key in the backend environment.

Local test evidence is encouraging but does not demonstrate a working production system. All 47 backend tests pass, but Supabase calls are mocked. No migrations have been applied to a real database; no real Auth, Storage, backup, disaster-recovery, domain, TLS, alerting, or live deployment test has run. The review/publication flow does not enforce different people for upload, review, and publication. The public endpoint intentionally makes the current PDF accessible to anyone with its short-lived signed links, so content eligibility and privacy approval are release blockers.

**Recommended status:** proceed only with a separately approved synthetic-data staging pilot. Do not upload candidate lists or other non-public information. Keep the existing printed notice board operating as the authoritative fallback.

## Readiness by area

| Area | Status | Evidence and remaining gap |
|---|---|---|
| Authentication and staff accounts | **Partially verified** | Frontend has no registration page; the backend calls Supabase `get_user` and requires `app_metadata.staff is True` (`backend/app/auth.py`, `frontend/src/auth/`). Tests cover missing/expired tokens and non-staff accounts. Supabase account settings and lifecycle were not live-tested. There is no MFA enforcement in the app, no account-admin UI/runbook, and no enforced separation of duties. The browser persists Supabase sessions (`persistSession: true`); session storage and revocation policy require departmental security approval. |
| Candidate-list and document privacy | **Untested; critical gate** | No candidate-list generator or real candidate data was found in the application fixtures. The public API returns the current PDF through signed URLs to unauthenticated visitors by design. There is no document classification, redaction, DLP, malware/content scan, or independent approval control preventing a staff member from publishing a PDF containing restricted information. Every file must be approved for public disclosure before upload/publication. |
| Hosting and departmental infrastructure | **Partially verified** | `render.yaml` describes a manually deployed API, and the README documents Cloudflare Pages and Supabase setup. Nothing is deployed. The Render region is not specified; the Supabase project region, Cloudflare account/domain ownership, vendor terms, data residency, procurement approval, and departmental policy compatibility are unknown. |
| Database and PDF backup/restore | **Partially verified** | Application-level restore is implemented and tested with mocks. SQL migrations describe current-publication constraints and event recording. Disaster recovery has not been run. Supabase database backups do not include Storage object bytes; the separate PDF backup in the README is a procedure, not an implemented or tested schedule. RPO/RTO and retention are unset. |
| Monitoring, logging, incident response | **Partially verified** | `/api/health`, `/api/ready`, sanitized error responses, security headers, and basic backend logging exist. There are no configured alert thresholds, log retention/drain, on-call ownership, incident contacts, or tested response exercise. `/api/health` is liveness; `/api/ready` only performs a database read and checks bucket existence/privacy. |
| Upload failure and publication recovery | **Partially verified** | Backend enforces a 10 MiB limit, PDF signature/ending marker, strict PDF parsing, duplicate checks, private bucket checks, and staged publication. Tests cover storage/database failures, interrupted uploads, failed publication, concurrent staging, and app-level restoration. These are mocked service tests, not actual database/storage outage, process-crash, load, or recovery tests. A process crash between Storage upload and metadata insert can leave a private orphan object. |
| HTTPS, domain and QR stability | **Partially verified** | Production frontend builds reject missing values and non-HTTPS API/Supabase origins; CORS requires explicit HTTPS frontend origins in production; HSTS/security headers are configured. Mocked tests show QR destination remains unchanged across publications and the QR image is downloadable at 300 dpi. DNS/domain control, certificates, live HTTPS, and QR scanning on printed output were not tested. Backend configuration does not validate `SUPABASE_URL` as HTTPS, and `PUBLIC_NOTICE_URL` permits localhost HTTP even in production mode. |
| Accessibility and mobile compatibility | **Partially verified** | Source contains semantic headings/regions, labelled form controls, status/alert announcements, visible focus styles, and responsive Tailwind layouts. Browser smoke checks at 320 px and 390 px found no horizontal overflow on the public page; the staff login setup page also rendered at 390 px. No WCAG audit, screen-reader/keyboard test, 200% zoom check, colour-contrast measurement, or real-device/browser matrix was run. Local console showed a missing `favicon.ico` 404. |
| Operational responsibilities and staff training | **Untested** | README gives basic deployment and upload steps, but there is no approved responsibility matrix, named operational owner, staff training/competency record, escalation roster, publishing policy, or support agreement. The dashboard identifies other actors only by abbreviated IDs. |
| Fallback to printed board | **Untested** | No product feature or formal operating procedure defines outage fallback. Existing printed notices must remain in service until the department approves and rehearses a fallback process. |

## Evidence reviewed

### Executed in this assessment

| Check | Result | Scope limitation |
|---|---|---|
| `backend\venv\Scripts\python.exe -m pytest -q` | **47 passed**, 1 Starlette/httpx deprecation warning | Test client and `MagicMock` Supabase client; no live service integration. |
| `npm run lint` | **Passed** | Static lint only. |
| `npm run build` with HTTPS placeholder values | **Passed**, 85 modules; staff portal split into its own chunk | No actual production URLs or credentials; does not validate hosting. |
| `npm audit --audit-level=low` | **0 vulnerabilities** | Frontend dependency advisory scan only. |
| `backend\venv\Scripts\python.exe -m pip check` | **No broken requirements found** | Does not replace a vulnerability audit. |
| Browser smoke at 320 px and 390 px | No horizontal overflow observed | Limited to a local dev server and representative pages; no full interaction/accessibility audit. Missing local `favicon.ico` returned 404. |

Backend tests specifically include `test_expired_supabase_token_is_rejected`, `test_upload_rejects_authenticated_non_staff`, PDF validation cases, `test_storage_failure_does_not_replace_current_publication`, `test_failed_publication_keeps_previous_publication_current`, `test_previous_publication_can_be_restored_after_storage_check`, public cache freshness, concurrent mock visitor/staff requests, and QR destination stability.

The local browser had no Supabase configuration and displayed the documented fictional demonstration notice and a staff setup message. This was not a live publication/authentication test.

### Prior security-review evidence and gaps

No standalone security report was found in the repository. The earlier read-only review recorded no confirmed vulnerabilities in its reviewed local scope; `npm audit` reported zero vulnerabilities and `pip check` found no broken requirements. That result is not a penetration test or approval for deployment. OWASP ZAP, Bandit, `pip-audit`, Ruff, `psql`, and the Supabase CLI were unavailable locally. GitHub Actions is configured to run Bandit, `pip-audit`, and `npm audit`, but no hosted workflow run was performed for this assessment.

The SQL migrations were inspected, not executed or schema-validated against PostgreSQL. There was no live Render, Cloudflare, or Supabase project to test.

## Critical unresolved risks and release gates

| Priority | Risk | Required gate before real-data pilot |
|---|---|---|
| **Critical** | A published PDF is intentionally public. If it contains candidate information or other restricted data, anyone can retrieve it while its signed URL is valid. The app has no redaction or content-classification control. | Department privacy/legal/data owner must define and approve permitted public content. Require documented human verification of the full PDF, including every page and attachment, before publication. Prohibit non-public data. |
| **Critical blocker** | Third-party hosting, data residency, domain ownership, procurement, contract, retention, and incident-notification terms have not been approved by the department. | Written MVD/department IT-security, privacy/legal, records-management, and procurement approval for each vendor, region, account, domain, and data flow. |
| **High** | Same staff identity can upload, confirm review, and publish; the database does not require distinct uploader/reviewer/publisher accounts. | Department policy must decide whether separation of duties is mandatory. If so, enforce it technically before use with real notices; an informal checkbox is not independent approval. |
| **High** | No MFA requirement or verified account lifecycle exists. Supabase project settings are not in source and were not inspected live. Browser sessions persist. | Disable public sign-up; provision unique named accounts; require department-approved MFA/password/session policy; define joiner/mover/leaver, account revocation, recovery, and access review procedures; test revocation. |
| **High** | Backup/DR for the database and PDF objects is not implemented or rehearsed. A database backup alone cannot restore the PDFs. | Set approved RPO/RTO and retention; automate separate encrypted Storage backups; verify SHA-256 metadata; perform and record a restore drill in an isolated project before go-live and on a scheduled cadence. |
| **High** | Previous-version restoration checks that Storage can create a signed link, but it does not download the object and compare its bytes to the recorded SHA-256 before reactivation. | Verify the object hash during restoration and disaster recovery; test missing, truncated, and hash-mismatched objects before allowing restore. |
| **High** | No alerting, on-call owner, tested incident process, or emergency unpublish/revoke workflow. A normal rollback changes the current publication but does not itself establish that already-issued signed URLs have been revoked. | Name 24/7 or business-hours response owners and escalation contacts. Rehearse containment for an incorrect/sensitive publication, leaked credential, and provider outage. Confirm how the Storage object and existing signed links are revoked. |
| **High** | Live SQL migrations, private-bucket policy, Auth configuration, signed URL behavior, and concurrent publish atomicity have not been verified against Supabase. | Apply migrations to a disposable project; verify grants/RLS/bucket privacy; run end-to-end synthetic upload/review/publish/restore and concurrent publication tests on the actual service versions. |
| **Medium** | Production environment validation is incomplete: `SUPABASE_URL` is accepted without an HTTPS check; `PUBLIC_NOTICE_URL` accepts localhost HTTP even when `APP_ENV=production`. | Before deployment, reject non-HTTPS production Supabase/public URLs and validate the approved department-owned hostname. Test the effective production environment before starting the service. |
| **Medium** | Public signed PDF links default to 300 seconds. A visitor who leaves the page open may later click an expired link; this timing/retry behavior has not been tested. | Test expiry and recovery with the real storage service. Provide a clear retry/reload route or a controlled endpoint that issues a fresh URL. |
| **Medium** | No rate limiting, brute-force policy, malware scanning, PDF active-content policy, or resource-exhaustion/load test was verified. | Configure and test Supabase Auth protections and edge/API abuse controls; review uploaded PDFs; load-test with synthetic documents and set service limits/alerts. |
| **Low** | Local browser requested `/favicon.ico` and received 404. | Add/confirm the approved production favicon before public launch. |

## Department approvals required

Obtain written approval from the relevant departmental owners for:

1. **Business/data owner:** what notice types are authorized for public release, who signs them, and which channel is authoritative.
2. **Privacy/legal:** public-disclosure basis, candidate/personal data handling, redaction, retention, records obligations, and incident notification obligations.
3. **IT/security:** vendor and subprocessor review, approved cloud region/data residency, identity/MFA, admin access, secrets management, encryption, domain/DNS, logging, and vulnerability response.
4. **Procurement/finance:** provider terms, recurring and overage budget, support/SLA, renewal, exit/data export, and deletion assurances.
5. **Records management:** retention schedule for originals, superseded PDFs, audit history, backups, and disposal.
6. **Accessibility owner:** applicable department standard and acceptance test for keyboard, screen reader, contrast, zoom, and mobile.
7. **Operations lead:** named publisher/reviewer/backup operator, training, on-call/escalation, outage fallback, and go/no-go authority.

This assessment makes no claim that any provider or deployment has been approved by a government department.

## Infrastructure and recurring cost estimate

Indicative USD pricing checked **2026-12-20** against the providers' public pages. These are not quotes, do not include taxes or departmental procurement fees, and do not establish that a plan is suitable or approved.

| Scenario/component | Indicative monthly cost | Notes |
|---|---:|---|
| Cloudflare Pages static frontend | **$0** on Free for this static-site usage | Free plan limits include 500 builds/month; custom domain registration/renewal is separate. |
| Render API service | **$7** for the listed sub-1-CPU, 512 MB compute | Render Hobby workspace is $0; a Render Pro workspace is listed at $25/month, plus service compute. The $7 tier has not been load-tested with PDF parsing. |
| Supabase Pro | **$25** starting plan | Pricing page says the included $10 compute credit covers one Micro instance; includes daily database backups (7 days), 100 GB file storage and 250 GB egress quotas before overages. Storage object bytes are not included in database backups. |
| **Lean single-project estimate** | **About $32/month** | Cloudflare $0 + Render $7 + Supabase Pro $25. Excludes domain, taxes, overages, external PDF backup, labor and support. This is a cost illustration, not a production recommendation. |
| Governance-oriented illustration | **About $631/month** | Render Pro workspace $25 + $7 compute + Supabase Team from $599, before optional PITR and other charges. Departmental vendor/security approval is still required; price does not itself confer government approval. |
| Supabase PITR add-on | **+$100/month per 7 days of retention** | Optional published price; confirm current terms and the department's RPO before selection. |

At the Supabase Pro egress quota, 250 GB is roughly 25,000 downloads of a maximum-size 10 MB PDF, before accounting for other traffic. Actual usage depends on document size, repeat downloads, retention, and cache behavior. Separate off-site Storage backup bytes, domain cost, overages, and staff operations are unpriced and must be budgeted. Free-tier services should not be used for a live public-notice pilot without a specific availability and backup exception.

Sources: [Render pricing](https://render.com/pricing), [Supabase pricing](https://supabase.com/pricing), [Supabase backup guidance](https://supabase.com/docs/guides/platform/backups), [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/), and [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/).

## Pilot deployment checklist

### Governance and readiness gates

- [ ] Obtain all approvals above; identify a department-owned stable public hostname and the owner of its DNS/certificate.
- [ ] Approve the exact document class and prohibit candidate/personal information unless the department explicitly authorizes that disclosure.
- [ ] Approve vendor regions, contracts, retention/deletion terms, support, incident notification, and annual cost.
- [ ] Decide and document whether upload, review, and publication must be performed by distinct staff.
- [ ] Set RPO/RTO, backup retention, service availability target, and incident escalation coverage.

### Staging and technical validation

- [ ] Create separate staging accounts/projects for Cloudflare, Render, and Supabase; restrict administrative access and enable department-approved MFA.
- [ ] Disable Supabase public sign-up; create named staff accounts; test authorization and revocation.
- [ ] Apply migrations `001_publications.sql` then `002_publication_restoration.sql`; verify table grants/RLS, security-definer function grants, private bucket, MIME restriction, and size limit.
- [ ] Set production-only environment variables. Keep the service-role key only in Render's secret store. Use HTTPS origins and the approved frontend CORS allowlist.
- [ ] Verify `PUBLIC_NOTICE_URL` resolves to the department-controlled public page and does not change between publications. Test TLS, redirects, QR print quality, and scan on multiple phones.
- [ ] Run synthetic PDF end-to-end tests, including malformed/encrypted/oversize PDFs, storage outage, database timeout, duplicate upload, failed publish, signed URL expiry, rollback, and restore.
- [ ] Run concurrency/load testing and check memory, response times, Supabase quotas, storage growth, and rate-limit behavior.
- [ ] Complete an independent dependency/security review and accessibility acceptance test. Record exceptions and remediation owners.
- [ ] Configure metrics/log retention, redacted logs, alerts, on-call contacts, incident playbooks, separate database and object backups, and a successful restore drill.
- [ ] Train and assess staff; conduct a tabletop outage and incorrect-publication exercise.
- [ ] Obtain a signed go/no-go from the department owner. Preserve printed notices and publish only approved synthetic material until then.

### Manual release and rollback

- [ ] Review the exact built commit and environment values; verify no secrets in the frontend bundle.
- [ ] Deploy manually to the approved staging target; verify `/api/health`, `/api/ready`, public metadata, PDF view/download, QR destination, and staff controls.
- [ ] Obtain operational sign-off before promoting to the approved pilot hostname.
- [ ] Immediately verify the public page and PDF from an unauthenticated device and scan the printed QR.
- [ ] Record publication ID, file SHA-256, approver, timestamps, and printed-board posting confirmation in the department's record system.

## Staff operating instructions

1. Use only your named, department-provisioned account and approved device/network. Never share credentials or signed PDF links.
2. Confirm the notice has an authorized release decision and that the full PDF contains only approved public information. Check every page, filename, title, dates, attachments, and redactions against the signed source.
3. In the staff dashboard, select the existing PDF (maximum 10 MiB), enter the approved title, and choose **Upload for review**. A failed upload must not be treated as published.
4. Open **Prepare private PDF preview** and compare the preview with the authorized source. Do not rely on the browser file-type check alone.
5. Complete review and publish only under the department's approved sign-off rule. Because the application does not enforce separate reviewer/publisher identities, follow the stricter department rule manually until a technical control is approved.
6. After publication, open the public notice page in a signed-out/private browser, verify the date/status and download/open the document. Scan the QR from a printed copy.
7. Post or update the physical notice board through the existing approved process. Record completion and keep it available as the fallback.
8. If anything is wrong, stop further publishing, notify the designated supervisor, and follow the rollback/incident procedure below. Do not upload repeatedly when the outcome of an earlier request is uncertain.
9. Sign out after use. Report lost devices, suspected credential sharing, or unexpected login prompts immediately.

## Rollback and incident-response procedures

These are proposed procedures; the department must name owners, contact channels, response times, and approve them before the pilot.

### Wrong or outdated publication

1. Stop further publication and notify the responsible supervisor/approver.
2. Confirm the correct version with the authorized source and choose **Restore current** for the previously approved version, if it is verified and available.
3. If no safe version exists, do not improvise a replacement. Keep the printed board authoritative and escalate to the system owner for an approved correction.
4. Verify the public page, PDF view/download, QR destination, and physical board from an unauthenticated device. Record the incident, affected publication IDs, decisions, timestamps, and corrective action.

### Suspected privacy disclosure or compromised account

1. Immediately notify the department incident lead, privacy/security contacts, and hosting operator. Preserve relevant audit records and timestamps; do not delete evidence.
2. Ask the authorized identity administrator to disable the named staff account/revoke sessions. Rotate the backend service-role credential if it may be exposed and update only the approved backend secret store.
3. The application has no dedicated emergency unpublish/revoke control. The hosting/storage administrator must use an approved containment action to block the affected object/API; do not assume restoring another publication revokes already-issued links. Signed URLs default to 300 seconds, but containment and notification decisions must not wait for expiry.
4. Keep the physical notice board active, notify affected internal owners, assess the scope with privacy/legal, follow departmental and contractual notification rules, and record evidence and decisions.
5. Resume only after credentials/access are reviewed, the affected document is contained, a corrected public version is approved, and the incident owner authorizes restart.

### Service, database, or Storage outage

1. Keep the printed board and existing authorized notice process in operation. Mark the digital service unavailable through the department's approved communication channel if needed.
2. Do not apply migrations, delete objects, or retry ambiguous uploads during an outage. Confirm current publication/history after service recovery before retrying.
3. The IT owner checks Render service events, `/api/health`, `/api/ready`, provider status, and approved logs. `/api/health` alone does not establish database/Storage readiness.
4. For data recovery, pause writes, restore database and matching PDF objects from a consistent recovery point in an isolated project, apply/verify migrations, compare object hashes, and test public view/download with synthetic data.
5. Switch users back only after the technical owner and department approver sign off. Reconcile any paper notices published during the outage and retain the incident record.

## Final recommendation

**No-go for live candidate data or unapproved public notices.** A synthetic staging pilot may proceed only after the department approves the vendors, regions, domain, account controls, privacy rules, fallback operation, and named owners. Before a live pilot, execute the migrations and end-to-end/restore tests against isolated real services, complete security and accessibility validation, and rehearse rollback and incident response. No deployment, publication, real-data processing, or government approval is represented by this report.
