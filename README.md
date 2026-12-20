# Kaithangu

Kaithangu is an MVD Digital Notice Board with an independently runnable React/Vite frontend and FastAPI backend.

## Backend

From `backend`, create and activate a virtual environment if needed, install dependencies, and start the API:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`. Its health endpoint is `http://localhost:8000/api/health`.

For staff uploads and live public notices, copy `backend/.env.example` to `backend/.env` and set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` on the server only. Set `PUBLIC_NOTICE_URL` to the approved, stable public webpage URL (for local development, `http://localhost:5173/` is allowed). It must be a webpage URL, not a PDF, storage object, or signed link. Keep it unchanged when publishing new notices; only an approved domain migration should require changing it and issuing a replacement QR. Set `FRONTEND_ORIGINS` to the comma-separated approved frontend origins in deployment; local Vite origins are the default. Never put the service-role key in the frontend.

Apply `backend/migrations/001_publications.sql` through `backend/migrations/008_restore_audit_write_permissions.sql` in order before using the publication API. The migrations create the publication table, transactional publication and restoration functions, immutable publication-event records, and private PDF bucket, then restrict direct writes to the restore-review and publication-event tables. The configured staff user's Supabase `app_metadata.staff` value must be `true`. `GET /api/publications/latest` returns the latest published metadata and short-lived PDF links with cache-prevention headers. `GET /api/public/qr` reports the configured QR destination; `/api/public/qr.png` serves the print-ready PNG and `/api/public/qr.png/download` downloads it.

## Frontend

In a separate terminal, from `frontend`, install the Node dependencies and start Vite:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (by default `http://localhost:5173`). The styles use Tailwind CSS. Without `VITE_API_URL`, the public page shows fictional sample data and staff dashboard API calls use the local backend at `http://localhost:8000`. Set `VITE_API_URL` in `frontend/.env.local` to connect the public notice page to the backend.

## Staff authentication

Copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_SUPABASE_URL` plus a public publishable or anon key. The example includes `VITE_API_URL=http://localhost:8000` for local development. Restart Vite after changing environment variables. The staff sign-in page is at `/staff/login`; the protected staff dashboard is at `/staff`. Staff can stage an existing PDF, preview it using a short-lived private signed URL, then confirm publication. Upload history includes staff audit IDs and timestamps; only the currently published notice is exposed publicly.

Disable public sign-ups in Supabase Auth and provision staff accounts through a trusted administrator workflow. Set each approved user’s server-managed `app_metadata.staff` value to `true`; users without that flag cannot access the staff portal. The frontend only uses the public anon/publishable key. Never put a service-role key in frontend environment variables or source code.

## Frontend checks

```powershell
npm run lint
npm run build
```

## Prototype deployment

Deployment is deliberately manual. The Render blueprint disables automatic deploys, and this repository does not run database migrations or deploy infrastructure from GitHub Actions. Use synthetic PDFs and a separate Supabase project for the prototype; do not upload real MVD candidate data.

### Cloudflare Pages frontend

Create a Pages project from this repository and configure:

- Root directory: `frontend`
- Build command: `npm ci && npm run build`
- Build output directory: `dist`
- Production variables:
  - `VITE_API_URL`: the Render API's public **HTTPS** origin, without a trailing path
  - `VITE_SUPABASE_URL`: the Supabase project URL
  - `VITE_SUPABASE_PUBLISHABLE_KEY`: the public publishable key (or use `VITE_SUPABASE_ANON_KEY` for older projects)

Production builds fail if these values are missing or the API/Supabase URLs are not HTTPS origins. `VITE_` values are compiled into the browser bundle: only use public values. Never set `SUPABASE_SERVICE_ROLE_KEY` or another secret in Cloudflare Pages. Configure equivalent non-production values for Preview builds, or disable previews until a separate staging backend is ready.

The `frontend/public/_redirects` file supports React Router deep links. Cloudflare serves Pages over HTTPS; for a custom domain, attach the domain and enable **Always Use HTTPS** in Cloudflare. The `_headers` file sets browser security headers and prevents caching `index.html`.

### Render FastAPI backend

Create a Render Blueprint from the repository root using `render.yaml`. The service uses `backend` as its root, binds Uvicorn to `0.0.0.0:$PORT`, uses the latest supported Python 3.12 patch selected by `.python-version`, and uses `/api/health` as its liveness check. Render terminates public TLS; use its HTTPS service URL in the frontend and QR configuration. The blueprint has automatic deploys disabled. Review and trigger each prototype deployment manually.

Set the `sync: false` values in Render's dashboard; secret values are not stored in this repository:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` (backend only)
- `PUBLIC_NOTICE_URL` (approved, stable HTTPS notice-page URL)
- `FRONTEND_ORIGINS` (exact HTTPS Cloudflare Pages origin(s), comma-separated)

`APP_ENV=production` requires explicit HTTPS frontend origins. The `SUPABASE_SERVICE_ROLE_KEY` must never be placed in Cloudflare, GitHub variables, or any `VITE_` variable. Render's `/api/ready` endpoint checks Supabase database access and that the configured Storage bucket exists and is private; it returns a generic unavailable response without exposing service details.

### Supabase setup and migrations

In a dedicated prototype Supabase project:

1. Disable public Auth sign-ups and provision only approved staff accounts; set staff authorization in server-managed `app_metadata`.
2. Apply migrations `backend/migrations/001_publications.sql` through `backend/migrations/008_restore_audit_write_permissions.sql` in order, using the Supabase SQL editor or an approved migration process.
3. Verify `kaithangu-notices` is private, PDF-only, and limited to the configured upload size. Confirm the publication table's RLS and function grants after migration.
4. Put the project URL and service-role key only in Render's environment settings. Use a public publishable/anon key in Cloudflare Pages.
5. Before enabling staff workflow, check `https://<render-service>/api/health` and `/api/ready`, then test a synthetic PDF from upload through public view, download, and restoration.

`/api/health` is a liveness check and does not prove Supabase is available. `/api/ready` is the dependency readiness check. Neither endpoint deploys migrations.

### Environment variable reference

| Variable | Location | Purpose / sensitivity |
|---|---|---|
| `APP_ENV` | Render | Set to `production`; non-secret. |
| `PORT` | Render | Supplied by Render; do not hardcode. |
| `SUPABASE_URL` | Render | Server-side Supabase project URL; non-secret configuration. |
| `SUPABASE_SERVICE_ROLE_KEY` | Render secret | Server-only privileged credential; never expose to frontend. |
| `SUPABASE_STORAGE_BUCKET` | Render | Private bucket name; defaults to `kaithangu-notices`. |
| `MAX_PDF_SIZE_BYTES` | Render | Backend upload limit; defaults to 10 MiB. |
| `SIGNED_URL_TTL_SECONDS` | Render | Lifetime of signed document links; defaults to 300 seconds. |
| `PUBLICATION_OFFICE_NAME` | Render | Public office label. |
| `PUBLIC_NOTICE_URL` | Render | Stable HTTPS notice webpage used by the permanent QR code. |
| `FRONTEND_ORIGINS` | Render | Exact HTTPS frontend origins allowed by CORS. |
| `VITE_API_URL` | Cloudflare build environment | Public HTTPS Render API origin, embedded in frontend build. |
| `VITE_SUPABASE_URL` | Cloudflare build environment | Public Supabase project URL. |
| `VITE_SUPABASE_PUBLISHABLE_KEY` or `VITE_SUPABASE_ANON_KEY` | Cloudflare build environment | Public browser key only; never use the service-role key. |

Local development values are documented in `backend/.env.example` and `frontend/.env.example`. Copy them to ignored local `.env` files; do not commit populated environment files.

### Backups, restoration, and monitoring

- Configure Supabase database backups/PITR according to the selected plan, and regularly export a separate database backup where managed backups are unavailable. Supabase database backups do **not** contain Storage object bytes; independently back up the private PDF bucket and verify object checksums against publication metadata.
- Test restoration in a separate project before relying on it. Pause publication writes, restore database metadata and matching Storage objects from a consistent recovery point, apply/verify migrations, confirm the bucket is private and the latest document hash matches, then exercise health/readiness and synthetic view/download before switching service configuration.
- The staff dashboard's restore action reactivates a superseded version and records publication/restore events. This application-level recovery is separate from disaster recovery of the Supabase database and Storage bucket.
- Monitor Render deploy/restart events, 5xx rates, `/api/health`, `/api/ready`, and backend database/storage errors. Monitor Supabase database health, backup status, Storage usage, and Auth activity. Alert thresholds and retention should be set by the deployment owner; never log tokens, service-role credentials, or PDF contents.
- GitHub Actions runs backend tests, frontend lint/build, `pip-audit`, Bandit, and `npm audit`. CI uses placeholder public URLs and keys only; it does not deploy or run migrations.

These settings are deployment scaffolding, not proof of a production deployment. The Render blueprint, GitHub workflow, and Supabase migrations still require manual validation in isolated prototype services.
