# UI Redesign — STEP 0 Inspection Report

Repo: `C:\Users\Informatics\default` · branch `finly` · HEAD `34dc420`
Scope of this report: **read-only inspection**. No source file was modified.
Git baseline captured in `REDESIGN_STEP0_GIT_BASELINE.txt` (`git status --porcelain`,
`git diff --stat`, branch/HEAD). Nothing staged, committed or pushed.

---

## 0. Blocking finding — another agent is editing this repository right now

Evidence collected at 06:53 local time:

| Evidence | Detail |
|---|---|
| New backend migration | `backend/schedule/migrations/0010_debtsessionchoice_per_conflict_slot.py` — mtime **06:26** |
| New backend model edit | `backend/schedule/models.py` — 06:08; `backend/schedule/debt_choices/services.py` — 06:10 |
| New frontend page | `frontend/src/schedule/pages/DebtChoicesPage.jsx` — mtime **06:11** |
| Frontend route edits | `App.jsx`, `schedule/ScheduleSpace.jsx`, `schedule/routes.js`, `schedule/routes.test.js` — 04:06–04:07 |
| Foreign processes | Django `runserver 127.0.0.1:8001 --noreload` (PID 6446) using a scratch DB `i7_dev.sqlite3`; two `npm run dev` (Vite) processes (PIDs 6369, 6275) |
| Process owner | Shell snapshots under `C:\Users\Informatics\.claude\shell-snapshots\` → **a Claude Code agent, not Qoder** |
| Git delta vs my previous snapshot | modified tracked files 53 → **63**, untracked entries 34 → **45** |

Additional backend facts (read-only):

- `DebtSessionChoice` was created as `OneToOneField` (migration `0009`, 03:55) and is being
  reworked to a per-conflict-slot FK (migration `0010`, 06:26) — **the model, the API shape
  and the tests are mid-flight**.
- `schedule/department_settings` has **no DRF serializer** (GET returns a hand-built dict, PUT
  consumes `request.data`) and is not registered in admin.
- `DebtSessionChoiceView` returns **400 instead of 404** for an unknown debt id.

**Consequence:** a full frontend redesign touches exactly the files that agent is editing
(`App.jsx`, `ScheduleSpace.jsx`, `routes.js`, `schedule/services/api.js`, the debt pages) and
depends on API shapes that are still changing. This is the compatibility blocker the brief
asks me to stop on. Decision requested before Phase 1 (see §10).

---

## 1. Architecture

| Topic | Finding |
|---|---|
| Build | Vite **7.3.8**, `@vitejs/plugin-react` 5, React **19.1.1**, `react-router-dom` **7.9.3**, `lucide-react` 0.544 |
| Entry | `index.html` → `src/main.jsx` → `src/App.jsx`; `main.jsx` imports **only** `src/index.css` |
| Router | `BrowserRouter` + `<Routes>`; one public route `/login`, everything else inside `<RequireAuth><MainLayout/></RequireAuth>` |
| Route table source | `src/App.jsx` (explicit routes) + **positional mapping** to `src/schedule/routes.js` (`SCHEDULE_ROUTES`) for the 8 M1 routes — index-coupled, fragile |
| Layout | `src/layouts/MainLayout.jsx` = sticky `Navbar` + optional mobile profile panel + `<main class="max-w-[1600px]">` + `<Outlet/>`. **No sidebar is mounted** |
| Navigation model | `src/layouts/navigation.js` → `NAV_SECTIONS` + `navigationPourRole(activeRole)` + `filArianePourChemin(pathname)`; `Navbar.jsx` relabels items with a hardcoded `if/else` chain |
| State / data fetching | No query library. Local `useState` + `useEffect` + `async` per page; `AuthContext` is the only global state |
| API client | `src/services/api.js`: `request()` with `VITE_API_BASE_URL` (default `http://127.0.0.1:8000/api/v1`), DRF `Token` header or session cookies + `X-CSRFToken`, `credentials: "include"`, `ApiError {status,data,url}`, 401 clears token. Error text via `src/services/errors.js` (`extraireMessage`, unit-tested) |
| Second API client | `src/attendance/services/api.js` — **hardcoded** `API_ROOT="/api/v1"`, ignores `VITE_API_BASE_URL`, separate token key `r2.token`, `credentials:"same-origin"`. Live: used by `TeacherAttendancePage`, rendered in a modal from `TimetablePage.jsx:487` |
| Auth flow | `AuthContext`: `GET /auth/me/` on boot → `normaliserUtilisateur` → roles; `login()` → `POST /auth/login/` (+ `setToken` if `token`), `logout()` → `POST /auth/logout/`; `activeRole` persisted in `localStorage` (`p4.activeRole`); `switchActiveRole` only accepts granted roles; demo fallback gated by `VITE_DEMO_MODE` |
| Route protection | `RequireAuth` (redirect to `/login` with `state.from`) and `RoleGuard` (renders a 403 card with “continue as …” buttons). Server remains the authority |
| i18n | **None.** No i18n library, no `t()`, no locale files, no language switcher. All strings are hardcoded French |
| RTL | **Not handled.** `<html lang="fr">`, no `dir` attribute, no logical properties, no `start/end` utilities. One hardcoded `dir="ltr"` in `src/attendance/manual_attendance/TeacherAttendancePage.jsx:165` |
| Dark mode | **None** (`color-scheme: normal`, no `prefers-color-scheme` block in `index.css` or `schedule.css`) → per brief, dark mode will **not** be added |

## 2. Styling system and dependencies

- **Tailwind v4** via `@tailwindcss/vite`; tokens declared in `src/index.css` inside `@theme`
  (`--color-brand-50…900` crimson `#E2001A`, `--color-canvas #F8FAFC`, `--color-surface #FFFFFF`,
  `--color-ink #1E293B`, `--color-hairline #E2E8F0`, `--font-sans Inter…`, `--shadow-card`, `--radius-card`).
  `prefers-reduced-motion` is already honoured globally.
- **Second, legacy CSS layer:** `src/schedule/schedule.css` (88 lines) defines `.card`, `.btn-primary`,
  `.btn-secondary`, `.btn-danger`, `.btn-small`, `.tabs`, `.data-table`, `.modal-backdrop/.modal`,
  `.week-grid`, `.schedule-card`, drag-and-drop classes and `@media print`. It hardcodes fallbacks
  against the Tailwind tokens. **All M1 pages use these raw classes, none of them import `design_system`.**
- **Dead CSS:** `src/styles.css` (277 lines, plain CSS, slate/sky palette) is **imported nowhere**.
- Fonts: `index.html` loads **Inter 400/500/600/700 from Google Fonts CDN** (no self-hosting, no
  Arabic coverage). `theme-color` meta is `#E2001A`.
- Dependencies installed: react, react-dom, react-router-dom, lucide-react. Dev: vite, plugin-react,
  tailwindcss, @tailwindcss/vite. **No ESLint, no Prettier, no TypeScript, no test framework beyond
  `node --test`** (`npm test` = `node --test "src/**/*.test.js"`), no `lint`/`typecheck` script.
- **Dependency decision (written justification, per brief):** no dependency is required for tokens,
  layout, RTL or a lightweight i18n layer (CSS variables + React context are sufficient). The only
  candidate additions are **self-hosted fonts** (`@fontsource/inter`, `@fontsource/noto-sans-arabic`)
  to satisfy “Latin + French diacritics + Arabic, offline-capable”. They are justified but must be
  installed **after** the concurrency blocker is cleared, because `package.json`/`package-lock.json`
  are shared with the other agent.

## 3. Route inventory

States legend: **L** loading · **E** empty · **X** error · **S** success feedback · **V** inline
validation · **C** confirmation on destructive/important action. “—” = not implemented today.

| Route | Component(s) | Roles | Endpoints (service) | States today | Priority |
|---|---|---|---|---|---|
| `/login` | `pages/LoginPage.jsx` | public | `POST /auth/login/`, `GET /auth/me/` (`AuthContext`) | L (button) · X (`Alert`) · V (HTML `required` only) | High |
| `/` | `pages/DashboardPage.jsx` + `layouts/UserProfileCard.jsx` | any authenticated | `/schedule/timetable/week/`, `/schedule/sessions/?status=REQUESTED&is_makeup=true`, `/notifications/`, `/presences/counters/`, `/presences/alerts/` | L (pulse skeleton) · E ×3 · X (403-aware) · S — · 565 LOC | High |
| `/charges` | `charges/ChargesPage.jsx` | A2,N1,N2,N3 | `/charges/campaigns/**` (needs, wishes, sheets, generate, proposals, confirm, assign, candidates, dashboard, remind, close), `/charges/my-proposals/`, `/departments/`, `/academic-years/`, `/modules/` | L (dashboard only) · E · X · S (`Notice`) · V (manual) · **C —** | High |
| `/emploi-du-temps` | `ScheduleSpace.TimetableRoute` → `schedule/pages/TimetablePage.jsx` (+ `WeekTimetable`, `SessionForm`, `MoveDialog`, `MakeupForm`, `TeacherAttendancePage` modal) | A1,A2,N1,N2,N3 | `/schedule/timetable/{week,semester,ics}/`, `/schedule/sessions/**` (CRUD, cancel, makeup, makeup-decision, absence, conflicts), `/schedule/rooms/`, `/programs/`, `/semesters/`, `/modules/`, `/teaching-assignments/` + legacy `/api/v1/attendance/sessions/{id}/{roster,records/bulk,close}` | L · E · X (+409 `ConflictList`) · S · V (`required`) · C = `window.confirm` only | High |
| `/emploi-du-temps/planification` | `schedule/pages/ScheduleAdminPage.jsx` (+ `CalendarPanel`, `ConflictReportPanel`) | N1,N2,N3 | `/schedule/timetable/overview/`, `/schedule/publications/**` (publish, approve, reject, cancel), `/schedule/calendar/`, `/schedule/conflicts/report/`, `/academic-years/` | L · E ×2 · X · S · V · C (reject modal; **no** cancel confirm) | High |
| `/emploi-du-temps/examens` | `schedule/exams/ExamsPage.jsx` | A1,A2,N1,N2,N3 | `/schedule/exams/**` (CRUD, publish, conflicts), `/schedule/reports/emd.pdf`, `/programs/`, `/schedule/rooms/` | L · E · X · S · V · **C —** (delete fires immediately) | Medium |
| `/emploi-du-temps/salles` | `schedule/rooms/RoomsPage.jsx` (+ `roomState.js`) | A2,N1,N2,N3 | `/schedule/rooms/` (GET/POST/PATCH), `/schedule/rooms/availability/`, `/faculties/` | **L —** (button `busy` only) · E ×2 · X · S · V · **C —** | Medium |
| `/emploi-du-temps/absences` | `schedule/pages/TeacherAbsencesPage.jsx` | A2,N1,N2,N3 | `/schedule/teacher-absences/`, `…/{id}/regularize/`, `…/{id}/decision/` | L · E · X · S · V — · **C —** | Medium |
| `/emploi-du-temps/rapports` | `schedule/reports/ReportsPage.jsx` | N1,N2,N3 | `/schedule/reports/{occupancy,workload,departments}/`, `timetable.pdf`, `occupancy.pdf`, `workload.pdf` | **L —** (`busy` only) · E ×3 · X · S · V · n/a | Medium |
| `/emploi-du-temps/parametres` | `schedule/pages/DepartmentSettingsPage.jsx` | N1,N2,N3 | `/schedule/department-settings/` (GET/PUT), `/programs/`, `/academic-years/` | L (**misuses `EmptyState` with an unsupported `message` prop**) · E · X · S · V (disabled button) | Medium |
| `/emploi-du-temps/dettes` | `schedule/pages/DebtChoicesPage.jsx` (no `profile` prop) | A1 | `/schedule/debt-choices/mine/`, `POST /schedule/debt-choices/{debtEnrollmentId}/` | L · E · X · **S —** (silent) · V — | High (API mid-flight) |
| `/attendance` | `pages/attendance/AttendancePage.jsx` | A2,N1,N2,N3 | `/presences/sessions/**` (open, roster, records, records/bulk, close), `/modules/` | L (`DataTable loading`) · E · X · S (`Alert success`) · V · **C —** | High |
| `/attendance/qr` | `pages/attendance/AttendanceQrPage.jsx` | A2 | `/presences/sessions/`, `…/{id}/qr/start/`, `…/{id}/qr/`, `…/{id}/qr/close/` | **L — · E — · S —** · X | High |
| `/attendance/qr/scan` | `pages/attendance/AttendanceScanPage.jsx` + `attendance/hooks/useQrScanner.js` | A1 | `POST /presences/qr/scan/` | L (camera state) · X ×2 · S | High |
| `/attendance/justifications` | `pages/attendance/JustificationsPage.jsx` | A1 | `/presences/me/absences/`, `/presences/absences/{id}/justification/` (multipart), `/presences/counters/`, `/presences/alerts/` | L · E · X · S · V | High |
| `/attendance/justifications/review` | `pages/attendance/JustificationsReviewPage.jsx` | N1,N2,N3 | `/presences/justifications/`, `…/{id}/decision/`, `…/{id}/document/` | L · E · X · S · V · C (decision modal) | High |
| `/attendance/reports` | `pages/attendance/AttendanceReportsPage.jsx` + `components/attendance/AbsencePolicyCard.jsx` | A2,N1,N2,N3 | `/presences/reports/` (+`?export=pdf|csv`), `/presences/counters/`, `/presences/reports/decision/`, `/presences/progres/{status,sync}/`, `/presences/modules/{id}/absence-policy/` | L ×2 · E ×2 · X · S · V · C (decision modal) · 605 LOC | High |
| `/attendance/exclusions` | `pages/attendance/ExclusionsPage.jsx` | A2,N1,N2,N3 | `/presences/exclusions/` (GET/POST), `…/{id}/decision/`, `…/{id}/document/` | L · **E —** · X · S · V · C (modal) | Medium |
| `/resources` | `pages/ResourcesPage.jsx` + `components/resources/*` | A1,A2,N1,N2,N3 | `/resources/**` (list, upload, detail, epingle, delete, versions, stats), `/modules/`, `/categories/`, `/modules/{id}/forum/`, `/forum/threads/{qid}/reponses/`, blob preview/download | L (pulse grid) · E · X · S · V · **C (delete modal)** · 630 LOC | Medium |
| `/resources/:id` | `pages/ResourceDetailPage.jsx` + `PreviewModal` | A1,A2,N1,N2,N3 | `/resources/{id}/`, blob preview/download | L (pulse) · **E —** · X · S | Low |
| `/design-system` | `pages/DesignSystemPage.jsx` | all 6 | none | static showcase | Low |
| `*` | `pages/NotFoundPage.jsx` | any | none | — | Low |

### Coverage vs the required page list

| Required | Status |
|---|---|
| Login / authentication | **Present** (`/login`) |
| Role dashboards | **Partial** — one role-aware `/` dashboard, no per-role dashboard routes |
| Timetable (view, generation, publication) | **Present** (`/emploi-du-temps`, `/emploi-du-temps/planification`) |
| Attendance: QR, manual, session management | **Present** (`/attendance`, `/attendance/qr`, `/attendance/qr/scan`; manual marking also inside the timetable modal) |
| Justifications | **Present** (student + review) |
| Absence counters and alerts | **Present but embedded** (dashboard + `/attendance/reports`) |
| Debt management and RG-21 session choices | **Partial** — A1 choice page exists; **no admin UI** for `POST/DELETE /debt-enrollments/` (backend endpoint unused) |
| Charges and vœux | **Present** |
| Resources | **Present** |
| **Grades** | **NOT PRESENT** — no grades app in `backend/` and no route. Will not be invented |
| Reports and PDF export | **Present** (schedule reports + attendance reports) |
| Department configuration | **Present** (`/emploi-du-temps/parametres`) |
| **Academic structure** | **NOT PRESENT as UI** — backend endpoints exist and are only consumed as referentials |
| **User management** | **NOT PRESENT** — `GET/POST /auth/users/` and `/role-grants/` have no frontend caller |
| Notifications | **Partial** — bell + dashboard only, no dedicated page |
| Other routes | `/emploi-du-temps/salles`, `/absences`, `/examens`, `/design-system`, `*` |

Per the brief (“do not add decorative controls or new features”), **Grades, Academic
structure and User management will be documented as absent, not created.**

### Dead / duplicated code (verified by import graph)

Not reachable from `App.jsx`: `src/styles.css`, `src/pages/OverviewPage.jsx`,
`src/layouts/Sidebar.jsx`, `src/attendance/index.js`,
`src/attendance/justifications/{DepartmentReviewPage,StudentJustificationsPage}.jsx`,
`src/attendance/manual_attendance/TeacherSessionsPage.jsx`,
`src/attendance/qr_attendance/{QrSessionPanel,StudentScanPage}.jsx`,
`src/attendance/pages/ExclusionWorkflowPage.jsx`,
`src/attendance/reports/AttendanceReportsPage.jsx` (duplicate of the live one),
`src/resources/**` (only `.gitkeep`).

Live but duplicated: `src/attendance/services/api.js` (legacy client),
`src/attendance/components/StatusPill.jsx` (via the timetable modal).

Three status components coexist (`design_system/StatusBadge`,
`attendance/components/StatusPill`, `schedule/components/ScheduleUi#ScheduleStatus`) and two
modals (`design_system/Modal`, `ScheduleUi#Modal`).

### Shared primitives today

| Primitive | Props / variants | Importers |
|---|---|---|
| `design_system/Alert` | `tone` info\|success\|warning\|error, `title`, `onDismiss` | 19 |
| `design_system/Button` | `variant` primary\|secondary\|danger\|ghost, `size` sm\|md\|lg, `loading`, `leftIcon`, `rightIcon`, `fullWidth`, forwardRef | 19 |
| `design_system/Card` | `title`, `subtitle`, `actions`, `footer`, `as`, `padded` | 15 |
| `design_system/DataTable` | `columns`, `rows`, `rowKey`, `emptyMessage`, `caption`, `dense`, `loading` | 6 |
| `design_system/Modal` | `open`, `onClose`, `title`, `description`, `footer`, `size`, `closeOnBackdrop`; portal + Esc + scroll lock | 10 |
| `design_system/StatusBadge` | `status`, `label`, `tone`, `size`, `withDot`, `statusTone()` | 12 |
| `components/ui/PageHeader` | `eyebrow`, `title`, `description`, `actions` | 11 (not used by any M1 page or Charges) |
| `schedule/components/ScheduleUi` | `WEEKDAYS`, date helpers, `ScheduleStatus`, `Notice`, `ConflictList`, `conflictsOf`, `WarningList`, `SuggestionList`, `SessionCard`, `Modal` | 14 |
| `attendance/components/Feedback` | `ErrorBanner`, `EmptyState` | 23 (de-facto feedback layer) |

Missing from the required component list: `IconButton`, `Input`, `Select`, `Checkbox`,
`Textarea`, `FormField`, `StatCard`, `Tabs`, `ConfirmDialog`, `Dropdown`, `Toast`, `Skeleton`,
`ErrorState`, `Breadcrumbs`, `Pagination`, `FilterBar`.

## 4. Role matrix (derived from backend code, not assumptions)

Authorization core: `authorization/permissions.py` `RoleBasedAccess` (superuser bypass; safe
methods use `read_roles`, empty/absent = any authenticated; unsafe use `write_roles`, empty =
superuser only) and `authorization/services.py` `active_grants` / `has_any_role` (unscoped call
matches **any** grant with that code; scoped call matches global **or** program/department/faculty
grant with parent inference). Perimeter enforcement therefore lives in the **services**
(`schedule/permissions.admin_program_ids`, `attendance/permissions.scope_program_ids`,
`academic_structure.views._structure_program_scope`, `charges.services.ensure_campaign_admin`).

| Role | Can see | Can do | Denied |
|---|---|---|---|
| **A1** student | own enrollments, absences, justifications, counters, alerts, exclusions; own cohort's **published** sessions and exams; all structural lists; resources of enrolled modules; own debt choices; notifications | QR scan, submit justification, choose a debt session | 403 on `/attendance/sessions`, `/attendance/reports`, all schedule writes, all academic writes, audit, `/auth/users/`, resource upload/stats. Out-of-cohort sessions/exams → **404** |
| **A2** teacher | own sessions (published + requested/rejected), own assignments, own attendance sheets, resources of any module, justifications/counters/alerts for own modules, reports | open/mark/close attendance, QR start/close, makeup request, declare/regularize own absence, upload/version/pin resources, submit charges wishes | publication approve/reject, room writes, structural writes, audit, absence-policy write (service 403), justification decisions |
| **A3** administration | `/auth/users/`, `/roles/`, own grants, notifications, structural lists, enrollments, teaching assignments | nothing meaningful | **403 on every `/schedule/*` read** (`can_read_schedule` = A1,A2,N1,N2,N3), all attendance, resources, audit |
| **N1** department | sessions/exams/rooms read, timetable overview, conflicts, publications, reports, teacher absences, department settings, justifications, counters, alerts, exclusions, charges, debt enrollments — **scoped to its department's programs** | session CRUD, direct publication, makeup/absence decisions, justification + alert decisions, exclusion **proposal**, department-settings write, debt enrollment, campaign admin in scope | publication approve/reject (N2/N3), room write (N2/N3), exclusion decision (N2/N3), **opening an attendance sheet** (POST requires A2 or N3), audit |
| **N2** faculty | everything N1 sees, over its faculty's programs | + room write (faculty-scoped), publication approve/reject, exclusion decision, audit read (**unscoped**) | attendance sheet open, justification/alert decisions (N1 only), absence-policy write |
| **N3** rectorate | global scope (`admin_program_ids → None`) | + academic-years write, `/auth/users/` write, `/role-grants/` create/destroy, integrations, attendance sheet open | views with empty `write_roles` (audit writes, **enrollments write**) unless superuser |

**Frontend/backend mismatches found (report only — backend is out of scope):**

1. `AuthContext.jsx` describes A3 as “Emploi du temps et scolarité”, but the backend returns 403
   on all `/schedule/*` for A3. `navigation.js` is correct; the label is not.
2. `navigation.js` exposes rooms / attendance / reports to N1 and N2, but room **write** is N2/N3,
   `POST /attendance/sessions` is A2/N3, and justification/alert/policy decisions are N1-only.
   UI must therefore show actions only where the backend permits, per role.
3. `StudentEnrollmentViewSet.get_permissions` returns a bare `RoleBasedAccess()` (no `write_roles`)
   → enrollment writes are superuser-only, contradicting its docstring. Backend bug, untouched.
4. Attendance views use DRF `IsAuthenticated` instead of `IsActiveAuthenticated` (inactive accounts pass).
5. `/auth/users/` read is unscoped (an N1 sees every account).
6. `ModuleAbsencePolicyView` lets N2/N3/A2 through the view gate, then the service 403s them.
7. Endpoints with no frontend caller: `/audit/events/`, `/roles/`, `/role-grants/`,
   `/auth/users/`, `/auth/change-password/`, `/debt-enrollments/`, `/enrollments/`,
   `/teaching-units/`, `/attendance/{exclusions,justifications}/{id}/document/`.

## 5. Test and build baseline (before any change)

| Check | Command | Result |
|---|---|---|
| Unit tests | `npm test` (`node --test "src/**/*.test.js"`) | **16 pass, 0 fail**, 159 ms. Files: `schedule/calendar/dragMove.test.js`, `schedule/routes.test.js`, `services/errors.test.js` |
| Production build | `npm run build` | **OK**, 3.87 s, 1756 modules. `index-*.js` **532.43 kB** (gzip 147.01 kB), `vendor-react` 50.68 kB, `vendor-icons` 14.58 kB, CSS **49.04 kB** (gzip 9.87 kB). Warning: chunk > 500 kB |
| Lint | — | **not configured** (no ESLint dependency or script) |
| Typecheck | — | **not configured** (no TypeScript, no `tsconfig.json`) |

Only 3 test files exist and none of them covers a component, so a redesign has **no automated
regression net for UI behaviour** — this is a risk, mitigated by role-by-role manual verification
and by adding tests only for new pure logic.

## 6. Reference site analysis — `https://bithack-mu.vercel.app/`

Extracted from the live page (computed styles + stylesheet custom properties).

**Type**
- Families: **Space Grotesk** (body + headings, 324 elements), **JetBrains Mono** (numerals,
  labels, 93 elements), **Archivo Black** (4 display accents).
- Scale observed: display 59.6 px and 49.07 px (mono, weight 500, `letter-spacing -1.96px`),
  `h1` **42.06 px / 500 / -1.26 px / lh 43.7**, `h2` **28 px / 500 / -0.56 px / lh 31.36**,
  `h3` **18 px / 500 / lh 24**, body **16 px / 400 / lh 24**, secondary **14 px / 500 / lh 20**,
  micro **12 px**, buttons **15 px / 500**.
- Weights used: 400 (328), 500 (92), 600 (2) — deliberately few.

**Color** (the site's own tokens, `--osca-*`)
- `--osca-ink #0d0d0f`, `--osca-text2 #5d5b54`, `--osca-muted #7c7a72`, `--osca-bg #fff`,
  `--osca-card #fff`, `--osca-raised #f8f7f4`, `--osca-line #0d0d0f1a` (10 % ink hairline),
  `--osca-accent #6b3ff0` with a full 50→950 ramp, `--osca-on-accent #fff`.
- Warm neutral ramp `--osca-slate-50…950` (`#f8f7f4` → `#0d0d0f`).
- Semantic: green `#15803d`, amber `#b45309`, red `#dc2626`, blue ramp.
- **No dark mode** (`color-scheme: normal`, no `prefers-color-scheme` rules).

**Spacing / layout**
- Container `max-width: 1160px`, inline padding `32px`; sections `96px 0`; gap rhythm
  **8 / 12 / 16 / 24 / 32 / 40 / 48 px**; card padding **24–28 px**; list rows `12px 0`.

**Radii / elevation / motion**
- Radii: **16 px** cards, **12 px**, **8 px** buttons, **6 px** nav links, pill (9999) for chips/bullets.
- Shadows: **essentially none** — 2 elements with `0 1px 3px rgba(0,0,0,.1), 0 1px 2px -1px`.
  Separation is done with 1 px hairlines and surface contrast.
- Motion: `150 ms cubic-bezier(0.4, 0, 0.2, 1)` for colour/border/outline; a few `500 ms`
  transitions; `:focus-visible { outline: 2px solid var(--osca-accent); outline-offset: 3px }`.

**Composition**
- White page, one violet primary button + one quiet outlined secondary, a single saturated violet
  card used as the only “hero” surface, mono numerals for data, violet inline links, pill bullets
  for status lines, hairline section dividers.

**What translates to an academic management dashboard**
- Hairline-separated white cards on a warm off-white canvas, no drop shadows → calmer dense data.
- 16 px card radius + 8 px control radius; 24 px card padding; 8/16/24 spacing rhythm.
- Two-weight typography (400/500) with negative tracking on headings; mono for codes, matricules,
  times, counters → excellent for timetables and attendance tables.
- Single violet primary, quiet secondaries, restrained accents.
- 150 ms transitions, visible 2 px focus ring with 3 px offset, reduced-motion safe.

**What does not translate (must be dropped)**
- 96 px section padding, 42–60 px display headings, and the marketing hero/CTA composition.
- Archivo Black display accents and the full-bleed violet hero card.
- Countdown/“doors open” mono numerals as decoration.
- Social/community link blocks and gallery grids.

**Contrast notes for our tokens (light mode)**
- `#6b3ff0` on white = **5.84:1** (passes AA for text and UI); white on `#6b3ff0` = 5.84:1.
- `#5d5b54` on white = **6.70:1** (use as muted text).
- `#7c7a72` on white = **4.30:1** → below 4.5, so restrict to ≥18.66 px bold or non-text; on
  `#f8f7f4` it is ~4.1:1 → do not use for text there.
- `#dc2626` on white = 4.83:1 (borderline) → prefer `#b91c1c` for error text.
- `#229ed9` on white ≈ 2.6:1 → not usable for text; use a darker info blue or the primary.

## 7. Design-system direction (to be implemented in Phase 1, not yet)

- Tokens in `src/index.css` (`@theme` + CSS variables) — no new CSS framework.
- Proposed palette: ink `#0d0d0f`, muted `#5d5b54`, faint `#7c7a72` (non-text only), canvas
  `#f8f7f4`, surface `#ffffff`, hairline `rgba(13,13,15,.10)`, primary `#6b3ff0`
  (+ ramp 50→950), success `#15803d`, warning `#b45309`, error `#b91c1c`, info = primary or a
  darker blue. **Decision needed:** adopt violet (reference) or keep the current crimson
  `#E2001A` institutional brand (see §10).
- Type: one family covering Latin + French diacritics + Arabic. Inter (already loaded) **plus**
  Noto Sans Arabic, self-hosted via `@fontsource/*`; mono (JetBrains Mono) for codes/times only.
  Scale: page title 28/500, section heading 20/500, card title 16/500, body 15/400, label 13/500,
  table text 14/400, status text 12/500.
- Spacing scale 4/8/12/16/24/32/48; radii 6/8/12/16/pill; shadows: none by default, one subtle
  `0 1px 2px rgba(13,13,15,.06)` for overlays only; one transition `150ms cubic-bezier(.4,0,.2,1)`.
- Components to add (reusing/extending the existing barrel so current imports keep working):
  `IconButton`, `Input`, `Select`, `Checkbox`, `Textarea`, `FormField`, `StatCard`, `Tabs`,
  `ConfirmDialog`, `Dropdown`, `Toast` (+ provider), `Skeleton`, `ErrorState`, `Breadcrumbs`,
  `Pagination`, `FilterBar`; refactor `DataTable` to a responsive card fallback; unify the three
  status components behind `StatusBadge`.
- No dark mode (app has none; reference has none).

## 8. Application shell direction (Phase 2, not yet)

- Sidebar generated from `navigation.js` (role-filtered), collapsible on desktop, off-canvas drawer
  with overlay + scroll lock + Escape on mobile; active state; **must add the four missing M1
  entries** (`absences`, `rapports`, `parametres`, `dettes`) so navigation matches `SCHEDULE_ROUTES`.
- Top bar: breadcrumbs (reuse `filArianePourChemin`), language switcher **FR default / AR**,
  notification bell (already wired to `/notifications/`), profile menu with name + role
  (reuse `UserProfileCard`), logout.
- Constrained content width (`1160–1280px` instead of `1600px`), consistent `PageHeader`, restrained
  route transition compatible with `react-router-dom` v7 (no router change).
- **Premise correction:** the brief says language switching should work “as it does today”. Today
  there is **no i18n and no switcher at all**, so this is new work, not a refactor. Proposed:
  a dependency-free `I18nProvider` + `t()` + `dir`/`lang` on `<html>`, FR as the default and
  complete dictionary, AR added incrementally with logical CSS properties.

## 9. Risks

| # | Risk | Evidence | Mitigation |
|---|---|---|---|
| R1 | **Concurrent agent** editing the same frontend/backend files | §0 mtimes, foreign processes, git delta | Stop and get a decision before Phase 1 |
| R2 | `DebtSessionChoice` API shape still changing (OneToOne → per-conflict-slot FK, no serializer) | migrations `0009`/`0010`, services 06:10 | Do not redesign `/emploi-du-temps/dettes` until stable |
| R3 | **Mock data can surface against a live backend** | `frontend/.env.local` sets `VITE_DEMO_MODE=auto`; `attendanceApi`/`notificationsApi` fall back on 404/405/501/502/503/504; `resourcesApi` synthesises a demo PDF when a file URL is missing | Brief forbids mock substitution → set `VITE_DEMO_MODE=false` for redesign/verification (needs approval: shared file) |
| R4 | `.env.local` points the frontend at **port 8001** (the other agent's scratch DB) | `VITE_API_BASE_URL=http://127.0.0.1:8001/api/v1` | Use our own base URL for verification without editing the shared file if possible |
| R5 | Two API clients, two token keys, two modals, three status components | §1, §3 | Consolidate behind the design system **without** changing request semantics; keep legacy client untouched unless behaviour is provably identical |
| R6 | No component tests; only 3 pure-logic test files | §5 | Role-by-role manual verification + screenshots; add tests only for new pure logic |
| R7 | Monolith pages (Charges 1037, Timetable 652 + SessionForm 374, AttendanceReports 605, Resources 630, Dashboard 565) | §3 | Refactor only where behaviour is provably unchanged; otherwise restyle in place |
| R8 | UI shows actions the backend denies for the active role (A3 label, N1 rooms/attendance/reports) | §4 | Derive action visibility from the role matrix; never rely on hiding alone |
| R9 | i18n/RTL is greenfield across ~40 files | §1 | Phase it; FR stays the default; RTL via logical properties and `dir`/`lang` |
| R10 | Destructive actions lack confirmation almost everywhere | §3 | Add `ConfirmDialog` on delete/cancel/close/publish — behaviour-preserving (action still calls the same endpoint) |

## 10. Decisions required before Phase 1 (blocking)

1. **Concurrency (R1/R2):** another agent is actively editing this repo. Options: (a) wait until it
   finishes and re-baseline, (b) proceed now on files it is not touching and defer the debt/M1
   surfaces, (c) proceed everywhere and accept merge risk.
2. **Mock/demo mode (R3/R4):** approve changing `VITE_DEMO_MODE` to `false` and pointing
   `VITE_API_BASE_URL` at the real backend for verification — or keep the current shared
   `.env.local` untouched and verify through a separate env.
3. **Primary colour:** adopt the reference violet `#6b3ff0`, or keep the institutional crimson
   `#E2001A` and only borrow typography/spacing/radii/elevation.
4. **i18n scope:** add the dependency-free FR/AR layer with full string extraction (large, touches
   every page), or add the switcher + `dir`/`lang` + shell/primitives strings first and extract
   page strings in a later phase.

## 11. Verification feasibility (Phase 5)

- Demo credentials exist and are documented: `docs/DEMO_KIT.md` — common dev password
  `demo12345`, accounts `N1-DEPARTEMENT`, `N2-FACULTE`, `N3-RECTORAT`, `ENS-0042` (A2),
  `ETU-2026-014` / `ETU-2026-099` (A1), `A3-LOGISTIQUE`.
- Those matricules **exist in `backend/db.sqlite3`** (verified read-only), and a Django server on
  `127.0.0.1:8000` answers `200` on `/api/v1/auth/csrf/`. A second server on `8001` (other agent)
  and a Vite dev server on `5173` are also live.
- Therefore role-by-role login is feasible against `127.0.0.1:8000` **provided** the frontend is
  pointed at it (R4) and demo mode is off (R3).
- No screenshot has been taken of the product yet; no page has been verified yet.

## 12. Implementation plan (phased, tied to real files)

**Phase 1 — Design system** (`src/index.css`, `src/design_system/*`, `src/components/ui/*`)
Tokens + the component list in §7, a11y (focus rings, focus trap, ARIA, reduced motion), unify
status components, `DataTable` responsive fallback. Risk: R5, R6. Reversible: new files + additive
token changes; existing exports stay.

**Phase 2 — Shell** (`src/layouts/MainLayout.jsx`, `Navbar.jsx`, new `Sidebar`/`TopBar`,
`navigation.js`, `UserProfileCard.jsx`, `NotificationBell.jsx`, `RoleSwitcher.jsx`, new `I18nProvider`)
Sidebar from role permissions (add the 4 missing M1 entries), breadcrumbs, language switcher,
profile menu, constrained width, route transition. Risk: R1 (these are exactly the files the other
agent edits), R8.

**Phase 3 — Pages**, in priority order: `/login`, `/`, `/emploi-du-temps`, `/emploi-du-temps/planification`,
`/attendance`, `/attendance/qr`, `/attendance/qr/scan`, `/attendance/justifications`,
`/attendance/justifications/review`, `/attendance/reports`, `/charges`, `/emploi-du-temps/dettes`
(**after R2 clears**), then `/emploi-du-temps/examens`, `/salles`, `/absences`, `/rapports`,
`/parametres`, `/attendance/exclusions`, `/resources`, `/resources/:id`, `/design-system`, `*`.
Each page gets: hierarchy, skeleton, empty state, actionable error, success toast, inline
validation, `ConfirmDialog` on destructive actions, role-correct actions.

**Phase 4 — Responsive + RTL** (all pages): 360 / 768 / 1024 / 1440; no horizontal scroll at 360;
≥44 px targets; tables → stacked cards; timetable → day agenda; modals → bottom sheet/full screen;
QR scanner full width with camera-permission and error states; logical properties; `dir`/`lang`;
mirrored icons and sidebar.

**Phase 5 — Verification**: `npm test` + `npm run build` vs the §5 baseline (lint/typecheck do not
exist — will be reported as such), real logins for A1/A2/A3/N1/N2/N3, walkthrough of QR attendance,
manual attendance, justification submit/review, RG-21 choice, timetable publish, PDF export,
notifications; screenshots at 360 and 1440 in FR plus key pages in AR; console/network check;
`git diff --stat` must show frontend-only changes.

**Out of scope / not to be created:** Grades, Academic-structure UI, User-management UI,
dark mode, new features, backend changes, `mobile/`, `CLAUDE.md`.

---

*Status: STEP 0 complete. No code written. Awaiting the §10 decisions before Phase 1.*
