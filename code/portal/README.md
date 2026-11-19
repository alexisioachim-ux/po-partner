# portal

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

React + Vite + TypeScript front-end (HLD-109), built in the portal image on the server and served by nginx, which proxies `/api/` to the `api` process. Since M15: the shell, the Tableau de bord and the Backlog. Layout and build: LLD §26.

- `src/api/`: the typed client, mirroring the API's read models; `src/lib/`: pure helpers (French formats, last visit, staged edits, labels), tested with Vitest; `src/components/`: the shell and shared pieces; `src/screens/`: one folder per screen.
- `npm run check` (type-check, ESLint, Vitest) and `npm run build` run in the image's build stage; a failure stops the deploy. On the Mac, `npm run lint` only (type-check and ESLint), like ruff for the backend.
