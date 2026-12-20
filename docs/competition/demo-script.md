# Three-minute Kaithangu demonstration

**Demo data:** synthetic PDFs only.  
**Environment:** use an isolated staging project only after an authorized operator configures Supabase and the stable public URL. No such live environment was verified for this package.

If staging is unavailable, do not simulate a successful login or publication. Show the local fictional demo page and its disclaimer, explain that the QR is disabled without backend configuration, and use the architecture diagram and test results for the workflow portions.

| Time | Demonstration | Narration |
|---|---|---|
| 0:00–0:25 | Introduce the public notice board problem and show the Kaithangu page. | “Kaithangu is designed to give visitors one stable webpage for the office’s latest approved daily PDF. It does not generate the candidate list; staff upload an existing document authorized for publication.” |
| 0:25–0:50 | Show the permanent QR and public URL in the configured synthetic staging environment. Scan it from a second device if available. | “The QR points to the notice webpage, not a temporary PDF link. The destination is configured separately from publication versions.” |
| 0:50–1:10 | Show the current notice metadata, then open and download the synthetic PDF. | “The page requests the latest published metadata without caching it. The PDF is stored in a private bucket and delivered through a short-lived signed link.” |
| 1:10–1:35 | Open `/staff/login`, sign in with a named staging-only staff account, and show the dashboard. | “The staff route is protected in the interface, and the API independently verifies the Supabase token and staff authorization.” |
| 1:35–2:00 | Select a synthetic PDF, enter a title, upload it, and show the private preview. | “The server checks size, media type, PDF markers, and parseability. A staged upload is not yet public.” |
| 2:00–2:20 | Review the preview and publish the synthetic notice. | “After review and confirmation, the current publication changes. The previous version remains in history. This prototype does not enforce two different staff members for upload and approval.” |
| 2:20–2:40 | Return to the same public webpage and refresh; demonstrate that the same QR destination now resolves to the new current PDF. | “The URL remains the same while the current document changes. The automated test verifies this behavior with mocked services; this live demonstration requires a prepared staging project.” |
| 2:40–2:52 | Show the history/restore option or explain it using the test evidence if restore is not enabled in staging. | “A previous version can be selected for restoration. Database and Storage disaster recovery still need a separate tested backup process.” |
| 2:52–3:00 | State the boundary and next step. | “This is a prototype: no government approval or live deployment is claimed. Only department-approved public notices may be published, and the printed notice board remains the fallback.” |
