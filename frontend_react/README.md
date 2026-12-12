# HirePilot recruiter workspace

React migration slice for recruiter authentication, overview, creation, history and assessment reports. The FastAPI backend and legacy frontend remain the source of candidate interview behavior. No production backend or legacy asset changes are required by this slice.

## Windows PowerShell

From the repository root, confirm the runtime before installing packages.

```powershell
node --version
npm.cmd --version
```

Use Node 24.15 or later in the Node 24 line. If the system install is older, either install Node 24 using your normal toolchain or use the following project-local x64 runtime. This uses the existing npm CLI with the portable Node executable and changes PATH for the current shell only. Keep the local runtime outside the frontend source tree.

```powershell
$repo = (Get-Location).Path
$npmCli = Join-Path (Split-Path (Get-Command npm.cmd).Source) 'node_modules/npm/bin/npm-cli.js'
npm.cmd install --prefix "$repo/.venv/phase8-node" --no-save --no-audit --no-fund --registry https://registry.npmjs.org node-win-x64@24.15.0
$phaseNode = "$repo/.venv/phase8-node/node_modules/node-win-x64/bin"
$env:PATH = "$phaseNode;$env:PATH"
& "$phaseNode/node.exe" --version
& "$phaseNode/node.exe" $npmCli --version

Set-Location "$repo/frontend_react"
& "$phaseNode/node.exe" $npmCli ci --engine-strict
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
& "$phaseNode/node.exe" $npmCli run dev
```

With a compatible system Node, the equivalent is:

```powershell
Set-Location C:/ai-interview-platform/frontend_react
npm.cmd ci --engine-strict
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev
```

Open http://127.0.0.1:5173/app/. Vite forwards same-origin /api/auth and /api/recruiter requests to the configured FastAPI target with /api removed. It also proxies the legacy HTML routes and their static scripts and stylesheet. The HTML scripts still use the API destinations already configured in the legacy code. Keep existing emailed URLs and the existing FRONTEND_URL configured on the backend during this rollout.

In a second shell, from the repository root, start the existing backend using its established backend-only configuration and isolated development database.

```powershell
Set-Location C:/ai-interview-platform
docker compose up
```

If PostgreSQL and Redis are already started and configured for local development:

```powershell
Set-Location C:/ai-interview-platform
.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Backend credentials stay in the backend process. The React application uses only same-origin endpoints; there are no provider keys or auth secrets in its build configuration. For synthetic browser testing, use the mocked suite below, which never needs email or LLM provider access.

## Verification

From frontend_react with compatible Node selected:

```powershell
npm.cmd run build
npm.cmd test
npx.cmd playwright install chromium
npm.cmd run test:e2e
```

With the portable runtime above, use the following equivalent to ensure npm and Playwright both run under it:

```powershell
& "$phaseNode/node.exe" $npmCli run build
& "$phaseNode/node.exe" $npmCli test
$env:PLAYWRIGHT_BROWSERS_PATH = "$repo/.venv/phase8-browsers"
& "$phaseNode/node.exe" ./node_modules/playwright/cli.js install chromium
& "$phaseNode/node.exe" $npmCli run test:e2e
```

The browser suite runs at loopback port 4174 with intercepted recruiter APIs. It uses only synthetic fixtures. The repository's isolated Python recruiter contract test exercises the existing POST/GET recruiter route bodies, PostgreSQL row persistence and owner filtering. Authentication and outgoing mail are substituted for that integration check. Use the existing isolated PostgreSQL fixture and development-only mode for the Python suite.

## Deploy and roll back

Build dist in a Node 24.15+ build stage with npm ci followed by npm run build. Serve dist at /app/ using an edge or static container. Route /app/assets/ directly to versioned assets, and deep links under /app/ to the React index. Reverse proxy /api/ to FastAPI with its prefix removed. Keep /candidate.html, /recruiter.html, legacy static assets, existing API paths, and the backend static root on their prior origin. Do not rewrite API or legacy 404s to the React index. Use HTTPS, response cache controls for private data and a no-referrer policy for the workspace. The React app does not deploy itself or change the current FastAPI static mount.

To roll back the recruiter canary, point the recruiter entry back to /recruiter.html and preserve the same backend and candidate URLs. Neither UI migration nor rollback requires a database migration. Candidate URLs intentionally remain /candidate.html?token=..., and report routes use a client-derived reference rather than an invitation token. Users may sign in again when switching workspaces because the two implementations use different storage policies.

## Contract limits

- Recruiter bearer auth is scoped to one browser tab, with restoration on reload and cache clearing on logout or 401. The existing backend has no refresh endpoint. Browser storage remains JS-readable; cookie-based authentication is outside this phase.
- The list endpoint is the only owner-scoped report source. Search and filters are local to the returned sessions. Backend pagination or detail routes are not assumed.
- The create API persists a batch before queuing provider submission. Phase 8C adds per-recruiter idempotency keys and a short deduplication window for identical batches across tabs. Outbox state is available on returned sessions. Delivery confirmation is unavailable. Transport failures with uncertain status direct the recruiter to reconcile history.
- Historical and experimental score methods are labeled where persisted. Unavailable scores have no numeric substitute. The report presents interview integrity observations for human review.

## Phase 8B verification

Verified with workspace-local Node 24.15.0 and npm 10.9.2. The strict TypeScript check and production build passed. Seven Vitest tests and 11 Chromium Playwright tests passed, including keyboard navigation at 1440, 820, 375 and 320 pixels, historical report rendering, and the unchanged candidate URL through the development proxy. The backend suite passed 178 checks, including 13 isolated PostgreSQL checks. Redis was skipped because no isolated service was configured. The held-out scoring check was skipped in development-only mode. Live deployment, other browser engines, and manual screen-reader verification remain outside the measured results.
