# Kaithangu frontend

The public MVD notice board and protected staff dashboard use React, Vite, Tailwind CSS, Supabase Auth, and the FastAPI backend. `src/data/mockNotices.js` and `public/demo-notice.pdf` contain fictional demonstration data only.

## Local development

Copy `.env.example` to `.env.local`. Set the public Supabase URL and publishable/anon key to enable staff sign-in; set `VITE_API_URL=http://localhost:8000` to use the local API. Start the frontend:

```powershell
npm ci
npm run dev
```

Public mock data remains available when the API URL is not configured in development. Staff sign-in displays a setup message if Supabase Auth configuration is missing.

## Production build

Cloudflare Pages should use `npm ci` followed by `npm run build`, with output directory `dist` and root directory `frontend`. Production builds require:

- `VITE_API_URL`: HTTPS origin of the Render API
- `VITE_SUPABASE_URL`: HTTPS Supabase project origin
- `VITE_SUPABASE_PUBLISHABLE_KEY` or `VITE_SUPABASE_ANON_KEY`: public browser key

These `VITE_` variables are embedded in the built client and must never contain server secrets. In particular, never set the Supabase service-role key in the frontend. See the repository root README for Render, Cloudflare Pages, Supabase migration, backup, and monitoring instructions.

## Checks

```powershell
npm run lint
npm run build
```
