# Kaithangu Competition Package

This folder contains a competition-ready description of the implemented Kaithangu prototype. It is based on the source, local tests, and limited browser checks; it does not claim a live deployment, government approval, or measured user impact.

## Package

- [Project submission](submission.md): abstract, problem and solution, architecture, technology, features, security, evidence, limitations, and impact.
- [Architecture diagram](architecture.mmd): Mermaid source for the implemented/configured flow.
- [Three-minute demo script](demo-script.md): demonstration plan using synthetic data only.
- [Production readiness assessment](../../PRODUCTION_READINESS_ASSESSMENT.md): broader go/no-go assessment and approval gates.

## Important scope clarification

Kaithangu does **not** create or verify an MVD candidate list. Staff select an existing PDF that the department has already approved for public release. The service validates the file format and controls staging/publication; it does not classify, redact, or scan the PDF for personal information. The latest published PDF is intentionally available to unauthenticated visitors by short-lived signed links.

Do not upload real candidate data or unapproved notices to a demo or staging system. The checked-in sample notice and test PDFs are fictional/synthetic.

## Local setup

Use Python 3.12 and Node.js 22. These steps run the backend and frontend independently.

### Backend

From the repository root in PowerShell:

```powershell
Set-Location backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

For a disposable Supabase test project, set the following values in `backend/.env`:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` — server only; never put this in frontend settings.
- `SUPABASE_STORAGE_BUCKET` — defaults to `kaithangu-notices`.
- `PUBLICATION_OFFICE_NAME`
- `PUBLIC_NOTICE_URL` — stable public webpage URL, not a PDF or signed link.
- `FRONTEND_ORIGINS` — comma-separated local or approved HTTPS frontend origins.

Disable public Auth sign-ups, provision a named test account, and set its server-managed `app_metadata.staff` value to `true`. Apply migrations `backend/migrations/001_publications.sql` through `backend/migrations/008_restore_audit_write_permissions.sql` in order to the disposable project. Verify that `kaithangu-notices` is private before testing.

Start the API:

```powershell
uvicorn app.main:app --reload
```

The API listens at `http://localhost:8000`. `/api/health` is a liveness check; `/api/ready` checks the database table and private bucket.

### Frontend

In another PowerShell terminal:

```powershell
Set-Location frontend
npm ci
Copy-Item .env.example .env.local
```

Set `VITE_API_URL=http://localhost:8000`, `VITE_SUPABASE_URL`, and a **public** `VITE_SUPABASE_PUBLISHABLE_KEY` or `VITE_SUPABASE_ANON_KEY` in `frontend/.env.local`. Never use the service-role key in the browser. Start Vite:

```powershell
npm run dev
```

Open the URL Vite prints (usually `http://localhost:5173`). The public page is `/`; the staff sign-in page is `/staff/login`. If Supabase settings are absent, sign-in reports that configuration is missing. If `VITE_API_URL` is absent during development, the public page intentionally displays fictional mock content and the QR section is disabled; this is not a live publication.

### Staff workflow

1. Sign in with an individually provisioned, authorized test account.
2. Select an existing synthetic PDF (maximum 10 MiB) and enter a title.
3. Upload for review, open the private preview, and check the document.
4. Confirm review and publish. Verify the public page from a signed-out browser.
5. Inspect upload history and, when needed, restore a verified previous version.

The frontend does not generate daily lists, schedule publication, or enforce distinct uploader/reviewer identities. Follow department policy; this package is not authorization to publish real notices.

## Checks and verified results

The following checks were executed in the project environment:

```powershell
# From backend
.\venv\Scripts\python.exe -m pytest -q

# From frontend
npm run lint
$env:VITE_API_URL = 'https://api.example.invalid'
$env:VITE_SUPABASE_URL = 'https://project.example.supabase.co'
$env:VITE_SUPABASE_PUBLISHABLE_KEY = 'ci-placeholder-public-key'
npm run build
npm audit --audit-level=low
```

Observed results: **47 backend tests passed** with one Starlette/httpx deprecation warning; frontend lint passed; a production build passed with HTTPS placeholder values (85 modules); `npm audit` reported zero vulnerabilities; Python `pip check` reported no broken requirements. Limited local browser checks at 320 px and 390 px found no horizontal overflow.

Backend tests use a test client, generated synthetic PDFs, and mocked Supabase calls. The migrations, real authentication, Storage, backup/restore, cloud deployment, and live end-to-end workflow have not been tested. OWASP ZAP, Bandit, `pip-audit`, Ruff, and a live load test were not run locally. See the [production readiness assessment](../../PRODUCTION_READINESS_ASSESSMENT.md) for detailed limitations and approval gates.

## Deployment status

The repository includes manual Cloudflare Pages and Render configuration, environment-variable documentation, health/readiness endpoints, and a GitHub Actions workflow. No deployment has been performed. Supabase migrations still require manual application and verification in an approved isolated project. Do not describe this prototype as production-ready or government-approved.
