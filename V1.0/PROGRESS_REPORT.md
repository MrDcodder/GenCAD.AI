# CAD Assist — V1.0 Progress Report

**Project root:** `V1.0/`
**Last updated:** 2026-09-26

---

## 1. Project Layout

```
V1.0/
├── PROGRESS_REPORT.md      # this file (project-level, not part of the app)
├── cad-assembly-viewer/    # the Next.js application (viewer + chat + auth + admin)
└── chat-page/              # standalone static HTML/CSS chat UI prototype
```

`cad-assembly-viewer/` is a self-contained Next.js 16.3.3 app. Everything it needs to run
lives inside that folder — config, lockfile, scripts and docs. `PROGRESS_REPORT.md` sits at
the `V1.0/` root because it tracks the whole project, not just the app.

| Path | Purpose |
| --- | --- |
| `cad-assembly-viewer/app/` | Routes: `/` (redirects to `/chat`), `/chat`, `/assistant`, `/viewer`, `/admin`, `/signin`, `/signup`, `/api/*` |
| `cad-assembly-viewer/components/` | `auth/`, `chat/`, `viewer/`, `admin/`, `ui/` |
| `cad-assembly-viewer/lib/` | `auth/` (session + store), `viewer/` (Three.js managers), `loaders/`, `exporters/` (export + conversion layer) |
| `cad-assembly-viewer/scripts/` | `set-role.mjs` — CLI role management |
| `cad-assembly-viewer/tools/cad-service/` | `server.py` — FreeCAD / OpenCASCADE conversion service (§3.5) |
| `cad-assembly-viewer/data/` | Runtime user data (git-ignored, see §6) |
| `chat-page/` | Standalone chat UI. Open `index.html` directly; no build step |

### Running the app

| Command | What it does |
| --- | --- |
| `start.bat` | Installs dependencies if `node_modules` is missing, runs `pnpm dev`, waits for port 3000, opens the browser |
| `typecheck.bat` | Runs `tsc --noEmit --pretty false` and reports pass/fail |
| `build-run.bat` | Installs dependencies if missing, runs `pnpm build`, then `pnpm start`, waits for port 3000, opens the browser |
| `pnpm set-role <email> <admin\|user>` | Change a user's role from the CLI |

All three scripts check for `pnpm` on `PATH` first and stop with a clear message if it is missing.

The FreeCAD conversion service **starts automatically** with the Next.js server. Next runs
`instrumentation.ts`, which spawns `FreeCADCmd.exe` (`lib/server/cad-service-autostart.ts`), so
`start.bat`, `pnpm dev` and `pnpm start` are all that is needed. The service is shut down with the
server, and it is safe to start the service manually beforehand — the autostart detects an existing
instance on `/health` and adopts it.

It listens on `http://127.0.0.1:8730` and is already pointed at by `.env.local`. Check it with
`Invoke-WebRequest http://127.0.0.1:8730/health`. To disable auto-start, set
`CAD_SERVICE_AUTOSTART=0` in `.env.local`. If FreeCAD is installed somewhere unusual, set
`FREECAD_CMD` to the full path of `FreeCADCmd.exe`.

---

## 2. Goal

A chat-assisted CAD workspace where a user describes a model in natural language, attaches
reference images or voice notes, and views the result in a 3D assembly viewer — with accounts,
per-user persistence and an admin panel for user management.

---

## 3. Status: Complete

### 3.1 Authentication & accounts
- Email/password signup and signin, logout, session persistence.
- Passwords hashed with salted `scrypt`; sessions stored as hashed tokens behind an
  `HttpOnly` `cad_session` cookie (7-day max age).
- Protected routes: `/chat`, `/assistant`, `/viewer`, `/admin`. Unauthenticated users are
  redirected to `/signin`.
- Signup collects first name, last name, date of birth, profile picture and a usage
  declaration, and writes a per-user `profile.md`.

### 3.2 Per-user data isolation
- Each account gets `data/users/<userId>/` containing `profile.md`, `state.json`,
  `attachments/`, `voice-notes/` and `models/`.
- Chat sessions hydrate on login and save on a debounce, scoped to the signed-in user.
- Image attachments upload to the user's own folder and are served through an
  ownership-checked route — one user cannot read another's files.
- Voice notes recorded in-browser with `MediaRecorder` and persisted per user.
- Opened models are recorded in the user's model list.
- Verified: no cross-user chat or attachment access; logout revokes access immediately.

### 3.3 3D assembly viewer
- **New accounts start with an empty viewer.** Accounts are created with an empty model list,
  and the "Rotary Drive Actuator" demo model is loaded only for the admin. Every other account
  sees the "No model loaded" empty state until they open a file of their own.
- Model loading, selection, and a hierarchical assembly tree.
- Display tools: shading/edges modes, grid, projection toggle, view cube with standard and
  isometric views.
- Section tool with per-axis clipping.
- Explode/collapse with adjustable offset, plus reset.
- Measure tool with multiple measurements and clear-all.
- Context menu, properties dialog, and reversible history with undo/redo.
- Jump points.
- Dock: bottom-centred horizontal layout, screen-edge placement, orientation toggle,
  dragging, centre-on-edge, and persistence. Panels open/close from the dock.
- Model paging (previous/next) and per-model deletion.
- **Export** in the dock, with all seven target formats as sub-options. The base model is
  treated as canonical STEP (`.stp`); every other format is produced by conversion on demand.
  Four are generated in the browser, three require a CAD conversion service — see §5.
- Chat and viewer reachable from each other; `profile.md` written on first sign-in.

### 3.4 Export and conversion

- `lib/exporters/` holds the export layer. `CadExportBackend` mirrors the import-side
  `CadConversionBackend`: it routes by format capability, so the UI never changes when a
  different backend is plugged in.
- **Local, from the display mesh (instant, no service needed):**
  - **STL** — binary STL via three.js `STLExporter`.
  - **OBJ** — via three.js `OBJExporter`; keeps the 58 per-part names.
  - **3MF** — OPC/ZIP package written by hand (stored entries + CRC32) containing
    `[Content_Types].xml`, `_rels/.rels` and `3D/3dmodel.model`. Declares `unit="millimeter"`.
  - **DXF** — 2D top view: triangle edges projected onto XY as `LINE` entities, plus the
    convex hull as a closed `LWPOLYLINE`. DXF is a 2D linework format, so this is a drawing,
    not a 3D solid.
- **Via the FreeCAD service (see §3.5):** STEP.
- `createExportBackend()` routes mesh/linework formats to the local backend and B-rep formats to
  the service, raising a specific, actionable message when the service is not configured.
- Repeated local exports of an unchanged model reuse the cached blob.

### 3.5 FreeCAD conversion service

`tools/cad-service/server.py` is a local HTTP service that runs **inside FreeCAD 1.1** and uses
its OpenCASCADE kernel. It is stdlib-only and needs no `pip` install.

| Command | What it does |
| --- | --- |
| `pnpm dev` or `pnpm start` | Starts the service automatically via `instrumentation.ts` (spawns `FreeCADCmd.exe`, adopts an already-running instance, stops the child with the server) |
| Manual start: `& "C:\Program Files\FreeCAD 1.1\bin\FreeCADCmd.exe" tools\cad-service\server.py` | Optional — only needed if you disabled `CAD_SERVICE_AUTOSTART` |
| `NEXT_PUBLIC_CAD_SERVICE_URL` in `.env.local` | Points the app at the service. Already set to `http://127.0.0.1:8730`; `.env.example` is the committed template |
| `CAD_SERVICE_AUTOSTART=0` | Opts out of auto-start |
| `FREECAD_CMD` | Full path to `FreeCADCmd.exe` if it is not in the usual install locations |
| `CAD_SERVICE_PORT` | Overrides the service port, passed by the autostart module |

- `GET /health` — FreeCAD version plus a per-format support matrix.
- `POST /convert?target=&name=&input=&source=` — body is the raw geometry bytes. Returns
  `X-Cad-Filename`, `X-Cad-Quality` (`analytic` / `faceted` / `linework`) and `X-Cad-Detail`.
- CORS is enabled because the viewer runs on a different port.
- **The original CAD bytes are preserved** (`CanonicalSource`) when a model is loaded from
  STEP/IGES, and exports convert from that source. This is what separates a real B-rep result
  from a faceted one:

  | Source | STEP result | Faces | Surfaces | Size |
  | --- | --- | --- | --- | --- |
  | `asm.step` (real CAD) | valid, 4 solids | 18 | `Cylinder`, `Plane` | 16 KB |
  | `asm.stl` (display mesh) | valid, 4 solids | 1024 | `Plane` only | 909 KB |

- Import side is wired to the same service: `FreeCadBackend` tessellates STEP/IGES to STL for
  Three.js. Native CAD upload therefore works, and the original file is kept for export.
- **DWG and Parasolid X_T are not available.** This was tested, not assumed: FreeCAD 1.1 throws
  `Unknown extension` for both, and `importDXF.export()` writes DXF content under a `.dwg` name,
  which would be a mislabelled file. The panel still lists them and states the reason. DWG would
  need ODA File Converter; X_T would need a licensed Parasolid translator.
- FreeCAD also exposes IGES and BREP, which the UI does not yet offer.

### 3.6 Chat
- Message list, composer, image attachments, model switcher, search and sidebar navigation.
- The former Grok chat component was replaced with a self-contained assistant UI. Verified: no
  `grok`/`groq` reference remains in `app/`, `components/`, `lib/` or `data/`.
- The standalone prototype in `chat-page/` mirrors this layout in plain HTML/CSS/JS.
- Chat and viewer are reachable from each other; `profile.md` is written on first sign-in.

### 3.7 Admin & roles
- `UserRole` is `user | admin`; legacy records were backfilled to `user`.
- Raj Sharma (`raj@gmail.com`, id `3ab0492e-fb5f-420f-974b-0e2e6ca166d3`) is the admin.
- `/admin` is a server-gated spreadsheet-style user-management page with 15 columns: name,
  email, role, date of birth, registered, last login, logins, messages, chats, images, voice
  notes, models, storage used, declaration status, and user ID. Columns sort, and the table
  filters by name/email/ID.
- Role changes are applied from the Role column and persist.
- An "Admin" badge and a "User Management" link appear in the chat sidebar for admins only.

### 3.8 Accessibility
- A `Tip` tooltip primitive built on Base UI, mounted globally via `TooltipProvider`.
- All 61 button usages across 13 component files have tooltips, including buttons that
  already show a text label. Native `title` attributes were removed to avoid duplicate
  tooltips.
- `Tip` derives `aria-label` from the tooltip text when the control has none, so every
  button also gained an accessible name. On `/viewer`, 33 of 33 buttons are labelled.
- Locked controls use `aria-disabled` rather than `disabled` so they stay hoverable and can
  explain *why* they are unavailable.

---

## 4. Verification

| Check | Result |
| --- | --- |
| `pnpm exec tsc --noEmit` | Clean |
| `pnpm build` | Passes — `/admin` and the role route registered as dynamic |
| Auth API suite | 32/32 |
| User-isolation suite | 10/10 |
| Browser auth flow | 22/22 |
| Viewer/chat persistence and access | 18/18 |
| Admin panel (browser) | Admin access, 403 for non-admin, 400 for self-demotion and invalid role, 404 for unknown user, promote→demote round-trip, sorting, filtering |
| Tooltips (browser) | Verified on hover across signin, chat, admin and viewer |
| Demo model scoping (browser) | Admin sees the Rotary Drive Actuator (14 parts, `rotary-drive-actuator.glb`); a newly signed-up non-admin sees an empty viewer with 0 parts and no demo. Zero console exceptions. |
| Export (browser, local formats) | All 7 formats listed in the dock panel. STL/OBJ/3MF/DXF each downloaded a real file from the 14-part demo. Zero console exceptions. |
| FreeCAD service (HTTP, all targets) | 10/10 behave as designed: `stp`, `step`, `iges`, `brep`, `stl`, `obj`, `3mf`, `dxf` return 200; `dwg` and `x_t` return 501 with a reason. Tested against both a mesh source and a STEP source. |
| FreeCAD service (browser, STEP source) | Uploaded `asm.step` through the viewer, then exported all 7 options. Downloads: `asm.stp` 16176 B, `asm.stl` 51284 B, `asm.obj` 241230 B, `asm.3mf` 186426 B, `asm.dxf` 65543 B. Parasolid and DWG showed their unavailability reason instead of downloading a broken file. |
| Export file validity (from a STEP source) | `asm.stp` re-read by OpenCASCADE: `isValid=True`, 4 solids, 18 faces, surfaces `[Cylinder, Plane]` — analytic, not faceted. `asm.stl`: 1024 facets, closed. `asm.obj`/`asm.3mf`: 1024 facets each. `asm.dxf`: 3 balanced SECTIONs, `$INSUNITS=4`, 1 LAYER, 768 LINE + 1 LWPOLYLINE, terminates `0/EOF`. |
| Export fallback (no CAD source) | Loading `asm.stl` gives no canonical source, so STEP export facets the mesh: 929197 B, 1024 planar faces, still `isValid=True`. Both branches verified in the browser. |
| Export file validity | STL: declared 3604 triangles, `84 + 3604 × 50 = 180284` = exact file size, re-parsed to 10812 verts. OBJ: 4191 v / 4191 vn / 3604 f / 58 named parts, re-parsed to 58 meshes + 3604 tris. 3MF: opened by `System.IO.Compression` (CRC-checked) with all 3 required OPC parts, XML parses, 4191 verts / 3604 tris, `unit="millimeter"`. DXF: 3 balanced SECTIONs, `$INSUNITS=4`, 3236 LINE + 1 closed LWPOLYLINE hull, terminates with EOF, hull start (-4.5, -2.1) matches the STL bbox min. |
| Dock layout | 514px wide, no horizontal overflow at 1600 / 1366 / 1280 / 1024 / 900 / 768px. |

> Note: `next.config.mjs` sets `typescript.ignoreBuildErrors: true`, so `pnpm build` will not
> fail on type errors. `pnpm exec tsc --noEmit` is the source of truth — run it before
> committing.

---

## 5. Known Limitations

- **AI model generation is not implemented.** The chat UI, attachments and viewer are ready,
  but no service converts prompts into geometry. The "Imagine" nav item is a placeholder.
- **STEP export depends on the local service.** It is started automatically by the Next.js
  server, but the service still needs FreeCAD installed locally and
  `NEXT_PUBLIC_CAD_SERVICE_URL` set. If FreeCAD is missing, the panel reports what is wrong
  instead of failing silently.
- **STEP from a mesh is faceted.** If the loaded model is not native CAD (an STL, or the
  procedural demo), the service can only build a faceted solid — 1024 planar faces instead of
  18 analytic ones. Load a STEP to get true surfaces. This is inherent to starting from a mesh,
  not a bug.
- **Parasolid X_T and DWG are not available.** Verified against FreeCAD 1.1: it throws
  `Unknown extension` for both, and `importDXF.export()` silently writes DXF bytes under a
  `.dwg` name. Shipping that would mean handing the user a file with the wrong format inside.
  Both remain listed with the reason. Fixing them needs ODA File Converter (DWG) and a licensed
  Parasolid translator (X_T) — neither is bundled with FreeCAD.
- **SolidWorks files cannot be read.** FreeCAD cannot open `.sldasm`/`.sldprt`; they must be
  saved as STEP first. The loader says so instead of failing silently.
- **The service binds to loopback only** and allows any CORS origin, which is fine for a
  single-machine install but is not a hardened multi-user deployment.
- **DXF export is 2D by nature** (top view), whether produced locally or by the service.
- **Local filesystem storage.** Auth and data are file-based under `data/`, which suits a
  single-machine install but not multi-instance deployment.
- **Admin access is role-based, not account-specific.** There is one admin, Raj. The role
  check is what gates the demo model, so it is the role — not a hardcoded account — that
  decides who sees it.
- **An admin cannot demote themselves** (blocked with 400) to prevent locking everyone out of
  the panel. With one admin this means the role cannot be changed from the UI at all.
- **No automated test suite in the repo.** Verification was done with temporary scripts that
  have been removed.

---

## 6. Notes

- `cad-assembly-viewer/.gitignore` already excludes `data/`, which holds real user data and
  hashed passwords and must never be committed. Note the project is not currently under
  version control, so nothing is being tracked at all yet.
- `AGENTS.md` and `CLAUDE.md` inside `cad-assembly-viewer/` are generated by `next dev`.
  Deleting them just causes them to be recreated on the next dev run.
- Only one account currently exists in the data store: Raj Sharma (admin), and it holds the
  single "Rotary Drive Actuator" demo model. No test accounts remain.
- A throwaway account was used to verify the FreeCAD pipeline end to end in a browser, then
  removed from `users.json`, `sessions.json` and `data/users/`. Note for future edits on Windows:
  PowerShell 5.1's `Set-Content -Encoding UTF8` writes a **BOM**, which breaks `JSON.parse` in
  the auth store. Use Node to rewrite those JSON files.