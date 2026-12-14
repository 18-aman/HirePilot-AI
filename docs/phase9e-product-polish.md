# Phase 9E · Product polish and workflow verification

HirePilot keeps its existing recruiter workspace, React candidate route, and legacy candidate and recruiter pages. This phase improves shared controls and loading behavior, trims recruiter interview reads, and verifies the complete synthetic recruitment flow. The local launcher continues to disable live AI and email.

## UI and accessibility changes

- Job, candidate, invitation, and reporting pages share control borders, focus rings, card radii, select styling, and form spacing. Tables have named scroll regions, and the interview list includes a caption for assistive technology. On narrow screens, status badges and actions wrap while wide tables scroll inside their regions.
- The recruiter shell stays mounted as its route content loads. A static skeleton and announced loading state replace a blank page. A failed route load presents a reload action. The login and registration views retain their existing credential handling.
- Candidate setup explains when the timer starts and when the browser asks for microphone access. Operations announce distinct preparation, submission, recovery, and ending states. A new question receives focus. Ending the interview opens a native dialog, focuses the continue action first, supports Escape, and returns focus to the trigger. Recruiter decision and archive dialogs follow the same focus pattern.
- Candidate deadlines, interview scoring, provider configuration, invitations, and report logic remain in their existing backend workflows. The React candidate route is still opt-in.

## Frontend performance

The production baseline was built before editing the source. The entry file was 555.52 kB minified and 165.06 kB gzip. Route-level lazy imports split out public candidate, authentication, overview, jobs, candidates, invitations, history, reports, and comparison. React, React Router, TanStack Query, and Zod remain shared dependencies. Charts use native meters with text values. The production configuration uses the bundler’s normal dependency graph without artificial chunk thresholds.

Overview and history use an authenticated compact summary endpoint with server-generated report hashes. Opening an assessment loads one owner-scoped report. The compact reads omit transcripts, résumés, and bearer tokens from the lists, and exclude bearer tokens and résumé text from the report response. The legacy recruiter API retains its original response. The existing query cache still shares overview and history data and is cleared on sign-out.

Measure with `node tests/measure-phase9e.mjs http://127.0.0.1:<port>` from `frontend_react` against a Vite production preview. Use the application base path `/app/` and set `HIREPILOT_CHROMIUM_PATH` to the installed Chromium executable. The script uses synthetic local responses, with 36 interview summaries and five transcript turns per session in the baseline, and takes the median of seven new browser contexts after one warm-up. The dashboard measurement waits for a recent session and analytics totals. The navigation measurement goes from an initialized overview to the Jobs list. Results describe this machine and fixture only.

| Production build or local browser measurement | Before | After |
|---|---:|---:|
| Entry JavaScript, minified | 555.52 kB | 292.10 kB |
| Entry JavaScript, gzip | 165.06 kB | 92.32 kB |
| JavaScript transferred by dashboard readiness | 163,654 bytes | 135,113 bytes |
| Synthetic interview-list response, JSON bytes | 118,311 bytes | 8,593 bytes |
| Document `DOMContentLoaded` | 256.3 ms | 175.4 ms |
| Dashboard data rendered | 539.0 ms | 531.4 ms |
| First Overview → Jobs navigation | 34.7 ms | 90.4 ms |

Dashboard readiness was effectively flat in this run. The first Jobs navigation fetched the deferred feature code and was slower. These figures use local production previews and browser performance marks, with synthetic JSON instead of real network or database time. The build passed without the earlier Vite chunk-size warning.

| Deferred feature file | Minified | Gzip |
|---|---:|---:|
| Sign-in and registration | 3.92 kB | 1.63 kB |
| Overview | 12.19 kB | 3.83 kB |
| Jobs | 12.58 kB | 3.59 kB |
| Candidates | 15.28 kB | 4.22 kB |
| Invitations | 9.01 kB | 3.48 kB |
| Interview history | 2.35 kB | 1.07 kB |
| Interview report | 10.21 kB | 3.34 kB |
| Comparison | 9.31 kB | 2.77 kB |
| Candidate interview | 20.44 kB | 6.73 kB |

These are the emitted feature files. Shared dependencies are transferred separately when required. The recruiter interview list still loads its full summary set, so pagination for very large workspaces remains outside this phase.

## Automated verification and screenshots

The complete backend suite passed 264 tests, including PostgreSQL and Redis integration. Vitest passed 14 tests, mocked Playwright passed 22, and full-stack Playwright passed six. Strict TypeScript and the production build succeeded. The workstation ran Node 22.16.0, which emitted package engine warnings during dependency installation. The repository declares Node 24.15 or later in the Node 24 release line for normal development.

The complete browser test signed up and signed in a recruiter, created and activated a job, associated a candidate with an application, issued an invitation, resumed the candidate interview after refresh with the same deadline, completed it, and opened the persisted report. It then verified notes, tags, a confirmed shortlist decision, owner scoping, public candidate payload isolation, dashboard counts against the persisted API result, and explicit attempt selection in comparison. The earlier browser cases also exercised worker-restart recovery and mock audio. All development database migrations remained at `0001`–`0006`. Phase 9E required no migration or development database writes.

The synthetic workflow ran axe-core WCAG 2.0 and 2.1 A/AA checks on visited login, registration, creation and invitation forms, candidate setup and interview, dashboard, lists, candidate details, report, and comparison. The audit caught activity links that depended on color alone. Persistent underlines resolved that finding. The seven screenshot views were also checked for document overflow at 320, 375, 768, 1024, and 1440 px. The keyboard check confirmed candidate dialog focus, Escape dismissal, and focus restoration. These are automated checks using installed Chrome (Chromium). Firefox and WebKit binaries were unavailable on this workstation. No physical-device or screen-reader run was performed.

- [Recruiter dashboard](phase9e-screenshots/dashboard.png)
- [Jobs](phase9e-screenshots/jobs.png)
- [Candidates](phase9e-screenshots/candidates.png)
- [Candidate details](phase9e-screenshots/candidate-details.png)
- [Interview report](phase9e-screenshots/report.png)
- [Comparison workspace](phase9e-screenshots/comparison.png)
- [Mobile candidate interview](phase9e-screenshots/candidate-interview.png)

## Manual demonstration

Start the documented isolated PostgreSQL and Redis services. From the repository root, run the offline backend.

```powershell
.\.venv\Scripts\python.exe dev\hirepilot.py serve
```

In a second PowerShell window from the root, start React.

```powershell
Set-Location frontend_react
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --port 5173 --strictPort
```

Open `http://127.0.0.1:5173/app/` to demonstrate recruiter registration, jobs, candidates, applications, notes, tags, and analytics. Use the deterministic full-stack browser fixture for interview completion and reports. The general offline launcher disables provider execution, while the fixture supplies deterministic providers and writes only synthetic records in an isolated `hirepilot_test` schema. [Local Docker setup](local-docker-development.md)

From `frontend_react`, with the isolated Docker services running, use the following command to repeat the deterministic demonstration.

```powershell
$env:HIREPILOT_CHROMIUM_PATH = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
npm.cmd run test:e2e -- --config playwright.phase8e.config.ts --grep 'Phase 9E complete recruitment'
```

### Physical-device and assistive-technology checklist

- On a physical microphone, try allow and deny permissions, record and review an answer, then test discard and fallback to typing using a synthetic invitation and mocked transcription.
- On a physical camera, verify permission prompts, visible preview, consent withdrawal, and camera release when the interview closes. Use synthetic content and the offline test backend.
- On Android Chrome and iOS Safari, exercise resume file selection, keyboard appearance, comparison scrolling, answer submission, reload recovery, and completion. Check portrait and landscape layouts.
- With a screen reader and keyboard, verify label announcements, route and question focus, timer warnings, dialog focus and Escape, validation errors, table headers, and chart descriptions. Device permissions, microphone and camera hardware, and actual screen readers require human verification.
