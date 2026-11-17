# GenCAD Frontend Architecture

## 1. Purpose and Scope

This document describes the frontend currently implemented in `V1.0/cad-assembly-viewer`. It covers the page and component structure, the React-to-Three.js boundary, chat and viewer state, CAD model loading and export, and the principal algorithms used by interactive viewer tools.

The word **model** here means a CAD/3D assembly represented in the browser. The frontend does not load or run the LLM itself; chat requests cross an application API boundary to the backend.

Implementation references:

- [package.json](./V1.0/cad-assembly-viewer/package.json)
- [app/](./V1.0/cad-assembly-viewer/app)
- [components/](./V1.0/cad-assembly-viewer/components)
- [lib/viewer/](./V1.0/cad-assembly-viewer/lib/viewer)
- [lib/loaders/index.ts](./V1.0/cad-assembly-viewer/lib/loaders/index.ts)
- [lib/exporters/](./V1.0/cad-assembly-viewer/lib/exporters)

## 2. Technology and Rationale

| Technology | Frontend use | Project impact | Why it is used |
|---|---|---|---|
| Next.js App Router | Page routing, server-rendered route guards, API-facing UI | Separates protected pages and client interactions while providing one application shell | Existing application framework and route structure |
| React 19 | Chat, auth, viewer panels, and local UI state | Keeps interface updates declarative and component-scoped | Suitable for the forms, panels, and status views surrounding the 3D scene |
| TypeScript | Types for chat, viewer state, assembly nodes, and export formats | Catches mismatched tool and state data during development | The viewer has multiple coordinated managers and UI controls that benefit from explicit contracts |
| Three.js | WebGL scene, cameras, object graph, raycasting, mesh loading/export | Enables local interactive inspection without sending every view operation to a server | Provides the rendering and geometry primitives used by the viewer |
| Tailwind CSS 4 | Layout, responsive styling, theme tokens | Keeps the application shell and tool panels consistent | Matches the existing UI implementation |
| Lucide React | Interface icons | Consistent visual language for viewer and chat actions | Existing icon library |
| Browser APIs | File input, object URLs, speech recognition, microphone capture, local storage | Supports local uploads, previews, voice input, voice-note recording, and dock preferences | Uses browser capabilities without a separate UI service |

The viewer uses an imperative Three.js controller behind React components. Three.js owns the high-frequency render loop; React receives state snapshots for user-visible controls rather than being updated for every animation frame.

## 3. Routes and Page Responsibilities

| Route | Responsibility |
|---|---|
| `/` | Redirects to `/chat` |
| `/chat` | Main authenticated chat page; uses the shared chat provider and `/api/chat` |
| `/viewer` | Authenticated CAD assembly viewer |
| `/assistant` | Separate authenticated UI prototype; its current response is a timed local echo, not a call to the LLM |
| `/signin`, `/signup` | Authentication forms; already-authenticated users are redirected to `/chat` |
| `/admin` | Administrative user-management page; access is guarded server-side |

The shared root layout installs the auth, chat-session, and tooltip providers. Protected pages check the session on the server before rendering their client interface.

The `/chat` page has navigation affordances whose labels include Search, Imagine, Automations, Skills, Projects, and History. The presence of a label does not mean that each item has a completed route or action.

## 4. Component and Runtime Architecture

### Application shell

- `app/layout.tsx` sets metadata, the dark theme, shared providers, and production analytics.
- `components/auth/auth-provider.tsx` requests `/api/auth/me`, exposes the current user and loading status, and posts to `/api/auth/logout` when signing out.
- `components/chat/chat-provider.tsx` owns the shared chat reducer and persistence lifecycle.
- Page components perform server-side route checks and compose the client-side interface.

### Chat interface

- `components/chat/chat-page.tsx` lays out the full chat navigation and links to the viewer.
- `components/chat/chat-conversation.tsx` renders full and compact chat variants, message history, image attachments, speech-to-text input, and voice-note recording.
- `components/chat/chat-provider.tsx` hydrates and persists conversation data and sends messages to the chat API.
- `components/chat/assistant-chat.tsx` is a separate prototype surface and should not be confused with the provider-backed `/chat` flow.

### Viewer interface

`components/viewer/viewer-app.tsx` creates and disposes one `ThreeViewer` for the canvas container, then wires its state snapshots into React. The surrounding components provide:

- `toolbar.tsx` — file loading, view controls, model paging, and panel toggles
- `assembly-tree.tsx` — hierarchy search, selection, visibility, and context actions
- `tools-panel.tsx` — display, selection, explode, section, measure, export, history, chat, and settings panels
- `view-cube.tsx` — standard camera views
- `properties-panel.tsx` — selected-part information
- `context-menu.tsx` and `status-bar.tsx` — context actions and current viewer status
- `export-panel.tsx` — format selection, progress, and download feedback

The principal imperative controller is [ThreeViewer.ts](./V1.0/cad-assembly-viewer/lib/viewer/ThreeViewer.ts). It coordinates the Three.js renderer, camera, assembly, selection, display, explode, section, and measurement managers.

### Main frontend data shapes

- `AssemblyNode`: UI hierarchy node with a stable tree `id`, display name, Three.js `objectId`, part/group flag, children, and optional metadata.
- `objectId`: maps to a Three.js object's UUID; managers use it to find the scene object.
- `ViewerState`: React-facing snapshot of the tree, selection, visibility, camera projection, display mode, explode/section/measure settings, active model, properties, and undo/redo history.
- `ChatMessage`: message ID, role, content, timestamp, and optional attachments.
- `PersistedChatState`: active session and the serializable sessions; pending browser `File` objects and in-flight work are not persisted.

## 5. Main Interaction and Data Flows

### 5.1 Viewer initialization

1. The authenticated page mounts `ViewerApp`.
2. Once auth loading completes, `ViewerApp` creates a `ThreeViewer` attached to its canvas container.
3. If a CAD conversion service URL is configured, it injects a `FreeCadBackend`; otherwise native CAD conversion is unavailable and reports an explicit error.
4. The viewer registers state and context-menu callbacks. User actions produce a `ViewerState` snapshot for React.
5. On unmount or auth-role change, the component disposes the viewer, listeners, observer, renderer, and associated controls.

### 5.2 Model load

1. The user selects a file or drops one onto the canvas.
2. `loadModel()` inspects the file extension.
3. GLB/GLTF, STL, and OBJ are loaded in the browser with the corresponding Three.js loader.
4. STEP/STP and IGES/IGS are sent to the configured CAD conversion service and loaded as a display mesh. The original CAD bytes are retained as a canonical source for later kernel-based export.
5. A tree is derived from the loaded Three.js object graph, and the model is added to the current in-memory model list.
6. The active root is installed in each viewer manager, the camera fits its bounds, selection and measurement state are reset, and React is notified.
7. The UI also posts the uploaded model name and source label to `/api/user/models`.

The file picker lists SolidWorks SLDASM/SLDPRT, but the current FreeCAD backend explicitly reports that these formats cannot be read and asks the user to save as STEP first.

### 5.3 Chat request

1. The user types text and may attach images.
2. Image previews use temporary browser object URLs. The provider uploads images to `/api/user/attachments` and associates stored attachment metadata with the message when available.
3. The provider appends the user message to its reducer state and sends the prompt, session ID, model selection, and attachment references to `/api/chat`.
4. A successful response becomes an assistant message. A failed response becomes a visible assistant error message.
5. For authenticated users, serializable chat state is saved through `/api/user/data` after a 500 ms debounce.

Voice dictation uses the browser SpeechRecognition API when available. Voice notes use `getUserMedia` and `MediaRecorder`, then upload the audio blob to `/api/user/voice-notes`.

### 5.4 Export request

1. The export panel checks that a model is active.
2. `createExportBackend()` routes tessellated formats to browser-side generation, kernel formats to the FreeCAD conversion service, and unsupported external formats to an explanatory error.
3. The selected backend creates a `Blob`; the frontend downloads it with a temporary object URL.
4. The UI shows success or the caught error and clears the pending state.

## 6. Frontend Models

In this document, **models** are the geometry and data representations the frontend stores or displays. **Algorithms** are the step-by-step procedures that transform or operate on those representations; they are documented separately in Sections 7-9.

### 6.1 CAD source and render model

| Model | Representation | Purpose and impact |
|---|---|---|
| Canonical CAD source | Original native-CAD filename, format, and bytes (`CanonicalSource`) | Retains the source for service-mediated export, allowing analytic geometry to be preserved where the CAD kernel supports it |
| Render model | Three.js `Object3D`/`Group` containing mesh geometry, materials, transforms, and `userData` | Provides the browser-ready scene used for display, picking, and mesh export; native CAD is rendered as a tessellated mesh |
| Demo model | Procedurally constructed rotary-drive assembly using primitive Three.js geometry and named materials | Provides sample viewer content for administrators without requiring an uploaded file |

These are not interchangeable. The render mesh is optimized for viewing and may lose B-rep surfaces and feature history; the canonical source is kept separately when available.

### 6.2 Assembly hierarchy model

`AssemblyNode` is the frontend tree representation:

| Field | Role |
|---|---|
| `id` | Tree/UI identity |
| `name` | Display name |
| `objectId` | UUID that links the node to its Three.js scene object |
| `isPart` | Distinguishes a selectable part from a grouping assembly |
| `children` | Child parts or assemblies |
| `meta` | Optional part number and material metadata |

This tree supports search, selection, visibility, context menus, and part counts. It is built from the loaded object graph and does not claim to be a native parametric feature tree.

### 6.3 Viewer state model

`ViewerState` is the snapshot passed from the imperative Three.js controller to React. It includes:

- Assembly tree and selected, hidden, and isolated object IDs
- Camera projection and display mode
- Explode amount and section-plane settings
- Measurement mode, activity, and completed measurements
- Active model name/index/count and selected-object properties
- Undo/redo history entries, cursor, and availability flags

Three.js remains authoritative for live scene objects and per-frame transforms. React uses snapshots to render controls and panels; the complete scene is not serialized into `ViewerState`.

### 6.4 Chat data model

Chat state is session-oriented. A persisted session contains its ID, messages, draft, and reply count. Each message contains an ID, role, content, timestamp, and optional attachment metadata. Pending browser `File` objects, object URLs, and in-flight requests are transient and are not suitable as durable model data.

## 7. Frontend Algorithms

Each algorithm below states its purpose, project impact, design rationale, and the steps implemented. Equations describe the operations used by the current code, not a guarantee of engineering-grade metrology.

### 7.1 File routing and assembly-tree construction

**Used for:** Converting user files into a renderable object graph and a selectable hierarchy.

**Impact:** Enables one viewer UI to work with browser-loadable mesh formats and native CAD files converted by the local CAD service.

**Why chosen:** The browser can render meshes efficiently, while the original B-rep file can remain available for analytic export.

**Steps:**

1. Normalize the extension to lowercase.
2. For GLB/GLTF, use `GLTFLoader`; for STL, use `STLLoader` and compute vertex normals; for OBJ, use `OBJLoader`.
3. For native CAD, preserve the original bytes, call the CAD backend, load the returned mesh, then release the temporary conversion URL.
4. Wrap a non-group object in a group so the rest of the viewer has one root type.
5. Recursively traverse the object graph. A mesh object or a leaf object is treated as a part; other nodes are treated as assemblies.
6. Assign a tree ID to each hierarchy node and retain the Three.js UUID as `objectId`.
7. For imported parts, initialize the default explode direction from the normalized local position. The demo assembly supplies explicit directions and part metadata.

An assembly tree node is a UI/interaction representation; it does not reconstruct a native parametric feature tree from a triangulated mesh.

### 7.2 Pointer picking and selection

**Used for:** Mapping pointer clicks and hover positions to a model part.

**Impact:** Powers selection, context menus, focus, and point-picking for measurements.

**Why chosen:** Raycasting reuses the rendered scene geometry, so the browser does not need a separate picking mesh.

**Steps:**

1. Read the canvas bounding rectangle.
2. Convert pointer coordinates `(clientX, clientY)` to normalized device coordinates:

   `x_ndc = 2 * (clientX - rect.left) / rect.width - 1`

   `y_ndc = 1 - 2 * (clientY - rect.top) / rect.height`
3. Create a camera ray from those coordinates using the currently active camera.
4. Intersect the ray against the model root recursively.
5. Skip helper objects, invisible hits, and hits on the clipped-away side of an active section plane.
6. Walk from the hit object toward its parents until the nearest object marked as a part is found.
7. A normal click selects that part; Shift/Ctrl/Meta-click toggles it in the selected set. Clicking empty space clears selection.
8. A double-click focuses the camera on the selected part's bounding box.

### 7.3 Assembly visibility and group operations

**Used for:** Hide/show, isolate, and show-all actions in the tree and tools panel.

**Impact:** Lets users inspect individual components without altering source geometry.

**Why chosen:** Visibility is tracked as sets of UUIDs and applied to scene objects, keeping group behavior consistent across the tree and viewer.

**Steps:**

1. For a selected assembly node, recursively collect all descendant part UUIDs.
2. Hiding adds the target part UUIDs to the hidden set.
3. Isolating replaces the isolate set with the selected parts; parts outside the set are hidden by the visibility predicate.
4. Showing all clears both sets.
5. Apply visibility to each known part object:

   `visible = not hidden(uuid) and (isolateSet is empty or uuid is in isolateSet)`

Group operations expand to their descendant parts before applying the predicate.

### 7.4 Camera framing and standard views

**Used for:** Fit-to-model, zoom-to-selection, standard views, and perspective/orthographic projection.

**Impact:** Makes large and small models inspectable with predictable camera framing.

**Why chosen:** Bounding-box-based framing scales with model dimensions rather than requiring fixed camera distances.

**Steps and calculations:**

1. Compute an axis-aligned bounding box and its size `(sx, sy, sz)` and center `c`.
2. Set the framing radius to `r = max(sx, sy, sz) / 2`; use a fallback radius of 10 for a degenerate box.
3. For perspective fit, calculate the distance:

   `d = (r * offset) / tan(verticalFov / 2)`

   where `verticalFov / 2` is converted from degrees to radians. The default fit offset is `1.4`.
4. Position the camera along the normalized isometric direction and set the OrbitControls target to `c`.
5. For zoom-to-selection, repeat using the selected object's bounding box and a minimum size of 1.
6. For standard views, use a predefined axis direction and a distance based on the stored model radius.
7. Animate camera position and target for 0.6 seconds with the ease-in/ease-out quadratic function:

   `e(t) = 2t^2` when `t < 0.5`; otherwise `e(t) = 1 - (-2t + 2)^2 / 2`.
8. Switch projection by transferring the current camera position and orbit target to the other camera, then update its projection matrix.

### 7.5 Exploded view

**Used for:** Separating assembly parts visually.

**Impact:** Reveals component arrangement while retaining the same object geometry.

**Why chosen:** Per-part direction vectors provide a lightweight animation without rebuilding meshes.

**Steps and calculations:**

1. On model setup, retain each part's original position `p0` and explode direction `v`.
2. Clamp the requested explode amount `a` to `[0, 1]`.
3. Smooth the current amount toward the target each frame:

   `current += (target - current) * min(1, dt * 8)`
4. Set each part position component-wise to:

   `p = p0 + v * a * 3.5`
5. At `a = 0`, the part returns to its original position; larger amounts move it farther along its configured direction.

For generic imported models, the default direction is based on the part's local position. Parts at the origin can therefore have a zero default direction; the demo assembly avoids that by supplying explicit directions.

### 7.6 Section view

**Used for:** Clipping the scene along the X, Y, or Z axis.

**Impact:** Exposes internal surfaces for visual inspection and makes pointer picking respect the visible side of the cut.

**Why chosen:** A renderer clipping plane is inexpensive and does not mutate or regenerate the model mesh.

**Steps and calculations:**

1. Compute the model's axis-aligned bounding box.
2. Read the selected axis bounds `lo` and `hi`.
3. Clamp section position `s` to the UI range `[0, 1]` and interpolate:

   `coord = lo + (hi - lo) * s`
4. Build a plane through that coordinate with the selected axis as its normal; reverse the normal when `flip` is enabled.
5. Enable the plane in Three.js renderer clipping.
6. If the visual cap option is on, place and scale a translucent quad at the cut coordinate.

**Important:** The cap is a visual plane overlay. It is not a Boolean cut, does not create closed solid geometry, and is not included as a generated section mesh.

### 7.7 Interactive measurements

**Used for:** Distance, angle, radius, and diameter annotations.

**Impact:** Provides immediate visual measurements and retains completed annotations in the viewer state/history.

**Why chosen:** Measurements use the same raycast hit points as selection and draw labels directly in the scene.

**Distance steps and calculation:**

1. Collect two world-space hit points `A` and `B`.
2. Compute Euclidean distance:

   `d = sqrt((Bx-Ax)^2 + (By-Ay)^2 + (Bz-Az)^2)`
3. Draw endpoint markers, a connecting line, and a midpoint label.

**Angle steps and calculation:**

1. Collect three world-space points `A`, `B`, and `C`; `B` is the vertex.
2. Form vectors `u = A - B` and `v = C - B`.
3. Compute `theta = arccos((u dot v) / (|u| * |v|)) * 180 / pi`.
4. Draw the two segments and label the angle at `B`.

**Radius and diameter steps and calculation:**

1. Require a picked object and find its first non-helper mesh.
2. Compute that mesh geometry's local bounding sphere.
3. Read the mesh world scale and calculate `r = sphereRadius * max(scaleX, scaleY, scaleZ)`.
4. Display `r` for radius or `2r` for diameter.

**Measurement limitation:** Radius/diameter currently come from a mesh bounding sphere, not from detecting an analytic circular face or cylindrical surface. They are approximations for arbitrary geometry. Distance and angle are computed from picked world-space points.

### 7.8 Display modes and highlights

**Used for:** Shaded, shaded-with-edges, wireframe, X-ray, and hidden-line views, plus selection and hover emphasis.

**Impact:** Changes visual inspection style without replacing the underlying geometry.

**Why chosen:** Materials and helper line geometry can be swapped independently of the model's source mesh.

**Steps:**

1. Capture each mesh's original material once.
2. For shaded mode, restore the original material.
3. For shaded-with-edges, restore the original material and add an `EdgesGeometry` overlay using a 30-degree edge threshold.
4. For wireframe or X-ray, create a temporary material; for hidden-line, use a dark surface with polygon offset and a light edge overlay.
5. For selection or hover, clone each mesh material and apply an emissive tint rather than mutating a shared base material.
6. Dispose temporary materials and edge geometries when switching or clearing modes.
7. Reapply selection and hover highlights after the display manager changes the base material.

### 7.9 Undo, redo, and history

**Used for:** Reverting supported viewer operations and navigating their history.

**Impact:** Provides reversible inspection edits without changing the original CAD document.

**Why chosen:** Command closures capture the before/after state needed by this in-memory viewer.

**Steps:**

1. Before recording a new command, discard commands after the current cursor (the redo branch).
2. Store the operation label, timestamp, undo callback, and redo callback.
3. If the previous command has the same label and occurred within 900 ms, update its timestamp and redo callback instead of adding another entry.
4. Keep at most 50 history commands.
5. Undo invokes the command immediately before the cursor, then decrements the cursor.
6. Redo invokes the command at the cursor, then increments the cursor.
7. Jump-to-history repeats undo or redo until the clamped target cursor is reached.

The history is in memory and resets when a different model is loaded. It is not a persistent CAD feature history. Camera movement and selection changes are not all history commands.

### 7.10 Rendering and resize lifecycle

**Used for:** Rendering the model, camera controls, explode animation, and the corner axis indicator.

**Impact:** Keeps interactive rendering independent from React's UI render cadence.

**Why chosen:** `requestAnimationFrame` is aligned with browser painting; a `ResizeObserver` responds to canvas-container layout changes.

**Steps:**

1. Schedule the next animation frame.
2. Get elapsed time from the clock and cap the frame delta at 0.1 seconds.
3. Update OrbitControls/camera animation and the explode interpolation.
4. Render the main scene and active camera.
5. Copy the inverse camera orientation to the corner axis helper and render it in a small scissored viewport.
6. On resize, update renderer size and both camera projection matrices.
7. On teardown, cancel the frame callback, disconnect the observer, unbind pointer events, dispose renderer/controls/helper resources, and remove the canvas.

### 7.11 Properties calculation

**Used for:** Showing details for one selected model, assembly, or part.

**Impact:** Surfaces basic geometry and transform information in the properties panel.

**Steps:**

1. Find the selected Three.js object and corresponding assembly-tree node.
2. Compute the object's world axis-aligned bounding box and dimensions.
3. Traverse descendant meshes and sum position-attribute vertex counts.
4. Count triangles as `indexCount / 3` for indexed geometry, or `positionCount / 3` for non-indexed geometry.
5. Read object position, Euler rotation converted from radians to degrees, scale, material/part metadata, and parent name.

Dimensions are bounding-box dimensions, not necessarily exact feature dimensions; the vertex and triangle totals describe the loaded display mesh.

## 8. Export Algorithms

### 8.1 Shared mesh tessellation

**Used for:** Browser-side STL/OBJ/3MF/DXF and mesh-based service conversion.

**Steps:**

1. Update world matrices for the root and descendants.
2. Traverse the scene and collect objects with mesh geometry and a non-empty position attribute.
3. For each vertex, apply that mesh's world matrix and append the transformed XYZ coordinates.
4. If the geometry is indexed, append its indices plus the accumulated vertex offset. Otherwise, generate sequential indices.
5. Compute `triangleCount = floor(indexCount / 3)` and record the number of source mesh objects.

The tessellation is a triangle mesh, not a B-rep. Local export traverses the model geometry; it does not bake clipping planes or hide/isolate visibility into the output. Object transforms, including exploded positions, are part of the world-space vertex coordinates.

### 8.2 Export routing and canonical CAD source

**Used for:** Choosing between browser mesh exporters and FreeCAD kernel conversion.

**Steps:**

1. Identify the selected format's capability: `tessellated`, `kernel`, or `external`.
2. Reject external formats with their configured explanation.
3. For tessellated formats, build/download the result in the browser.
4. For STEP, require the FreeCAD conversion service.
5. If the loaded model has retained native CAD bytes, send those bytes to the service to preserve analytic surfaces where supported.
6. Otherwise, serialize the displayed model as STL and send that mesh to the service; the resulting solid-format conversion is faceted.

The project treats STEP as its canonical interchange format. Native CAD bytes are retained specifically to avoid exporting a triangulated display mesh when an analytic source is available.

### 8.3 Export cache key

Browser export results are cached by format. The current key combines triangle count, object count, and a 32-bit FNV-style hash over sampled, rounded X coordinates from the tessellated positions. The sample interval is approximately one point per 64 vertices.

This is a performance shortcut, not a full-content or cryptographic hash: it samples only one coordinate, so it should not be used as a dataset identity, provenance checksum, or guarantee that two distinct meshes cannot share a key.

### 8.4 DXF top-view projection

**Used for:** Producing 2D XY linework from a 3D triangle mesh.

**Steps and calculations:**

1. For each triangle, project each vertex `(x, y, z)` to `(x, y)`, discarding `z`.
2. Add each of the triangle's three edges to a set. Endpoints are rounded to four decimal places and sorted so the same undirected edge is deduplicated.
3. Deduplicate projected points using their four-decimal XY key.
4. Sort points lexicographically by X and then Y.
5. Build lower and upper hulls with the monotone-chain method. For origin `O` and points `A`, `B`, use:

   `cross(O,A,B) = (Ax-Ox)*(By-Oy) - (Ay-Oy)*(Bx-Ox)`
6. While the last turn has `cross <= 0`, remove the previous hull point; concatenate the lower and upper hulls.
7. Write deduplicated triangle edges as DXF `LINE` entities and the convex hull as a closed `LWPOLYLINE`.

The DXF is projected linework, not a solid or a hidden-line drawing; edges from every triangle are written, including edges that may be occluded in the current camera view.

### 8.5 3MF package generation

**Used for:** Producing a unit-declared, mesh-based 3D-printing package in the browser.

**Steps:**

1. Serialize tessellated vertices and triangles to the 3MF model XML and declare the unit as millimeters.
2. Escape the model name for XML and format coordinates to four decimal places.
3. Package the model XML, content-types declaration, and OPC relationship file as ZIP entries.
4. Calculate CRC-32 for each entry. Each byte updates the checksum through a lookup table; each table entry is built using eight right-shift/XOR rounds with reflected polynomial `0xedb88320`.
5. Write ZIP local headers, file data, central-directory records, and the end-of-central-directory record. Entries use the ZIP stored method (no compression).

The output contains the tessellated mesh. It does not preserve CAD feature history or analytic surfaces.

### 8.6 STL and OBJ

Three.js `STLExporter` writes binary STL; `OBJExporter` writes OBJ text from the active model. The frontend uses these mature library exporters rather than implementing their file grammars itself. STL represents triangles; OBJ can retain object/part names available in the scene graph.

## 9. Frontend State Algorithms

### 9.1 Reducer updates

Chat state is divided into sessions, each containing messages, draft text, pending attachments, and an in-flight reply count.

1. The reducer receives a typed action such as draft change, attachment add/remove, send, receive, or hydrate.
2. `updateSession` finds the target session; if it does not exist, the current state is returned unchanged.
3. A new state and updated sessions object are created, leaving the prior state immutable.
4. Sending appends the user message, clears draft and pending attachments, and increments pending replies.
5. Receiving appends the assistant message and decrements pending replies without going below zero.

### 9.2 Hydration and debounced persistence

1. Wait until auth resolution completes.
2. If there is no user, reset chat to the initial state.
3. For a signed-in user, fetch `/api/user/data` and hydrate persisted sessions.
4. Exclude transient `File` objects and reset pending attachments when hydrating.
5. When serializable chat state changes, wait 500 ms before issuing a PUT to `/api/user/data`; cancel the pending timer if another change arrives first.
6. On provider unmount, clear response timers and revoke temporary object URLs.

### 9.3 Attachment and audio handling

- The chat composer accepts image MIME types, makes a local object URL for immediate preview, and uploads the file to the authenticated attachment endpoint.
- When sending, stored file metadata is preferred; otherwise the temporary preview URL remains attached to the message.
- Dictation uses `SpeechRecognition` or `webkitSpeechRecognition` when supported; the first transcript result replaces the draft.
- Voice-note recording collects `MediaRecorder` chunks, stops microphone tracks, creates a WebM blob, and posts it to the voice-note endpoint.

## 10. Design Decisions and Current Limitations

- **Local-first visualization:** Mesh loading, inspection, and several export formats run in the browser; native CAD conversion and analytic STEP export use the local FreeCAD service.
- **Keep source bytes where possible:** Retaining native CAD bytes avoids losing analytic geometry when the displayed model is tessellated.
- **Separate managers:** Camera, assembly, selection, display, explode, section, and measurement logic are isolated to keep UI actions focused and scene cleanup manageable.
- **Snapshot UI updates:** The viewer sends React state on meaningful changes, not on every rendered frame.
- **Current model state is session-local:** The viewer's loaded model list and most viewer settings are not persisted across reloads. Dock placement/orientation/draggability settings use browser local storage.
- **Mesh-based measurements have limits:** The radius/diameter tool uses a bounding sphere and can differ from a true circular feature measurement.
- **Sectioning is visual:** It clips rendering and adds a plane overlay; it does not generate a closed cut solid.
- **Exports have different fidelity:** Mesh exports and service conversions from STL are faceted. STEP can preserve analytic geometry only when a canonical CAD source is available and supported by the conversion backend.
- **Prototype route:** `/assistant` currently simulates an assistant echo; use `/chat` for the provider-backed chat request flow.
- **No frontend dataset catalog yet:** Dataset selection, audit, and preprocessing are described in [system_architecture.md](./system_architecture.md), but are not implemented as frontend workflows in the current component tree.

## 11. Frontend Validation

The package provides:

- `pnpm build` — Next.js production build and type/build validation.
- `pnpm test` — Node tests for the existing TypeScript libraries, including CAD service and exporter coverage.
- `pnpm test:e2e` — Playwright browser tests.

Use the smallest relevant test after changing a specific frontend feature; run the full build and browser suite for cross-cutting UI or routing changes.
