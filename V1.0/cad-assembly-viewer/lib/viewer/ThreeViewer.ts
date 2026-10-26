import * as THREE from "three"
import { CameraManager } from "./CameraManager"
import { SelectionManager } from "./SelectionManager"
import { AssemblyManager } from "./AssemblyManager"
import { ExplodeManager } from "./ExplodeManager"
import { SectionManager } from "./SectionManager"
import { MeasurementManager, type MeasurementSnapshot } from "./MeasurementManager"
import { DisplayManager } from "./DisplayManager"
import { buildSampleAssembly } from "./sample-assembly"
import { loadModel, buildTreeFromObject, type CadConversionBackend, type CanonicalSource } from "../loaders"
import type {
  AssemblyNode,
  DisplayMode,
  ProjectionMode,
  SectionAxis,
  StandardView,
  ViewerState,
  MeasureMode,
} from "./types"

export interface ContextMenuPayload {
  x: number
  y: number
  partId: string | null
}

interface ModelEntry {
  name: string
  root: THREE.Group
  tree: AssemblyNode
  source?: CanonicalSource
}

interface HistoryCommand {
  id: string
  label: string
  timestamp: number
  undo: () => void
  redo: () => void
}

interface AssemblyStateSnapshot {
  selectedIds: string[]
  hiddenIds: string[]
  isolatedIds: string[]
}

interface ModelStateSnapshot extends AssemblyStateSnapshot {
  displayMode: DisplayMode
  explode: number
  section: {
    enabled: boolean
    axis: SectionAxis
    position: number
    flip: boolean
    cap: boolean
    opacity: number
  }
  measurements: MeasurementSnapshot
}

export class ThreeViewer {
  private container: HTMLElement
  private renderer: THREE.WebGLRenderer
  private scene: THREE.Scene
  private camMgr: CameraManager
  readonly selection = new SelectionManager()
  readonly assembly = new AssemblyManager()
  readonly explode = new ExplodeManager()
  readonly section: SectionManager
  readonly measure: MeasurementManager
  readonly display = new DisplayManager()

  private modelRoot: THREE.Group | null = null
  private tree: AssemblyNode | null = null
  private models: ModelEntry[] = []
  private modelIndex = 0
  private readonly demoModelEnabled: boolean

  private grid: THREE.GridHelper
  private axisScene: THREE.Scene
  private axisCamera: THREE.PerspectiveCamera
  private axisHelper: THREE.AxesHelper

  private raycaster = new THREE.Raycaster()
  private pointer = new THREE.Vector2()
  private clock = new THREE.Clock()
  private rafId = 0
  private resizeObserver: ResizeObserver
  private autoRotate = false

  private stateListener: ((s: ViewerState) => void) | null = null
  private contextMenuListener: ((p: ContextMenuPayload) => void) | null = null
  private historyCommands: HistoryCommand[] = []
  private historyCursor = 0
  private historySequence = 0
  private cadBackend?: CadConversionBackend

  // pointer tracking to distinguish click vs orbit-drag
  private downPos = new THREE.Vector2()
  private downButton = -1
  private moved = false

  constructor(container: HTMLElement, cadBackend?: CadConversionBackend, options?: { demoModel?: boolean }) {
    this.container = container
    this.cadBackend = cadBackend
    this.demoModelEnabled = options?.demoModel ?? false
    const width = container.clientWidth
    const height = container.clientHeight

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.setSize(width, height)
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this.renderer.setClearColor(0x0d0f12, 1)
    this.renderer.autoClear = false
    container.appendChild(this.renderer.domElement)
    this.renderer.domElement.style.display = "block"
    this.renderer.domElement.style.touchAction = "none"

    this.scene = new THREE.Scene()
    this.scene.background = new THREE.Color(0x0d0f12)

    this.camMgr = new CameraManager(this.renderer.domElement, width, height)

    // lights
    const hemi = new THREE.HemisphereLight(0xffffff, 0x30343a, 0.9)
    this.scene.add(hemi)
    const key = new THREE.DirectionalLight(0xffffff, 1.6)
    key.position.set(12, 20, 14)
    key.castShadow = true
    key.shadow.mapSize.set(2048, 2048)
    key.shadow.camera.near = 1
    key.shadow.camera.far = 80
    const sc = key.shadow.camera as THREE.OrthographicCamera
    sc.left = -25
    sc.right = 25
    sc.top = 25
    sc.bottom = -25
    this.scene.add(key)
    const fill = new THREE.DirectionalLight(0x9fb4d6, 0.4)
    fill.position.set(-14, 8, -10)
    this.scene.add(fill)

    // grid
    this.grid = new THREE.GridHelper(60, 60, 0x2a2f36, 0x1a1e23)
    ;(this.grid.material as THREE.Material).transparent = true
    ;(this.grid.material as THREE.Material).opacity = 0.6
    this.scene.add(this.grid)

    // managers needing scene/renderer
    this.section = new SectionManager(this.renderer, this.scene)
    this.measure = new MeasurementManager(this.scene)

    // corner axis indicator
    this.axisScene = new THREE.Scene()
    this.axisCamera = new THREE.PerspectiveCamera(50, 1, 0.1, 10)
    this.axisCamera.position.set(0, 0, 3)
    this.axisHelper = new THREE.AxesHelper(1.4)
    this.axisScene.add(this.axisHelper)

    this.bindEvents()

    this.resizeObserver = new ResizeObserver(() => this.onResize())
    this.resizeObserver.observe(container)

    if (this.demoModelEnabled) this.loadSample()
    this.animate()
  }

  // ---------- lifecycle ----------
  onStateChange(cb: (s: ViewerState) => void) {
    this.stateListener = cb
    this.emit()
  }

  onContextMenu(cb: (p: ContextMenuPayload) => void) {
    this.contextMenuListener = cb
  }

  private onResize() {
    const w = this.container.clientWidth
    const h = this.container.clientHeight
    if (w === 0 || h === 0) return
    this.renderer.setSize(w, h)
    this.camMgr.setSize(w, h)
  }

  dispose() {
    cancelAnimationFrame(this.rafId)
    this.resizeObserver.disconnect()
    this.unbindEvents()
    this.section.dispose()
    this.camMgr.dispose()
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }

  private collectAssemblyIds(node: AssemblyNode, output: Set<string>) {
    output.add(node.objectId)
    node.children.forEach((child) => this.collectAssemblyIds(child, output))
  }

  private sameIds(left: Iterable<string>, right: Iterable<string>) {
    const a = new Set(left)
    const b = new Set(right)
    return a.size === b.size && [...a].every((value) => b.has(value))
  }

  private sameAssemblyMutation(left: AssemblyStateSnapshot, right: AssemblyStateSnapshot) {
    return this.sameIds(left.hiddenIds, right.hiddenIds) && this.sameIds(left.isolatedIds, right.isolatedIds)
  }

  private captureAssemblyState(): AssemblyStateSnapshot {
    return {
      selectedIds: this.selection.getSelected(),
      hiddenIds: [...this.assembly.hidden],
      isolatedIds: [...this.assembly.isolated],
    }
  }

  private restoreAssemblyState(snapshot: AssemblyStateSnapshot) {
    this.assembly.restoreState(snapshot.hiddenIds, snapshot.isolatedIds)
    this.selection.setSelection(snapshot.selectedIds)
    this.updateSectionBounds()
  }

  private captureModelState(): ModelStateSnapshot {
    return {
      ...this.captureAssemblyState(),
      displayMode: this.display.mode,
      explode: this.explode.getAmount(),
      section: {
        enabled: this.section.enabled,
        axis: this.section.axis,
        position: this.section.position,
        flip: this.section.flip,
        cap: this.section.cap,
        opacity: this.section.opacity,
      },
      measurements: this.measure.getSnapshot(),
    }
  }

  private restoreModelState(snapshot: ModelStateSnapshot) {
    this.assembly.restoreState(snapshot.hiddenIds, snapshot.isolatedIds)
    this.selection.setSelection(this.selection.getSelected())
    this.display.setMode(snapshot.displayMode)
    this.selection.setSelection(snapshot.selectedIds)
    this.explode.setAmount(snapshot.explode)
    this.section.set(snapshot.section)
    this.measure.restoreSnapshot(snapshot.measurements)
    this.updateSectionBounds()
  }

  private updateSectionBounds() {
    if (!this.modelRoot) {
      this.section.set({ enabled: false })
      return
    }
    const box = new THREE.Box3().setFromObject(this.modelRoot)
    if (box.isEmpty()) this.section.set({ enabled: false })
    else this.section.setBounds(box)
  }

  private recordHistory(label: string, undo: () => void, redo: () => void) {
    const timestamp = Date.now()
    this.historyCommands.length = this.historyCursor
    const previous = this.historyCommands[this.historyCommands.length - 1]
    if (previous && previous.label === label && timestamp - previous.timestamp < 900) {
      previous.timestamp = timestamp
      previous.redo = redo
    } else {
      this.historyCommands.push({ id: `history-${++this.historySequence}`, label, timestamp, undo, redo })
      if (this.historyCommands.length > 50) this.historyCommands.shift()
    }
    this.historyCursor = this.historyCommands.length
  }

  undoHistory() {
    const command = this.historyCommands[this.historyCursor - 1]
    if (!command) return
    command.undo()
    this.historyCursor -= 1
    this.emit()
  }

  redoHistory() {
    const command = this.historyCommands[this.historyCursor]
    if (!command) return
    command.redo()
    this.historyCursor += 1
    this.emit()
  }

  jumpHistory(cursor: number) {
    const target = THREE.MathUtils.clamp(Math.round(cursor), 0, this.historyCommands.length)
    while (this.historyCursor > target) {
      this.historyCommands[this.historyCursor - 1].undo()
      this.historyCursor -= 1
    }
    while (this.historyCursor < target) {
      this.historyCommands[this.historyCursor].redo()
      this.historyCursor += 1
    }
    this.emit()
  }

  private resetHistory() {
    this.historyCommands = []
    this.historyCursor = 0
  }

  clearHistory() {
    this.resetHistory()
    this.emit()
  }

  // ---------- model loading ----------
  private setActiveModel(entry: ModelEntry, fit = true, notify = true) {
    if (this.modelRoot) this.scene.remove(this.modelRoot)
    this.modelRoot = entry.root
    this.tree = entry.tree
    this.scene.add(entry.root)

    this.selection.setRoot(entry.root)
    this.measure.clear()
    this.assembly.setRoot(entry.root, entry.tree)
    this.explode.setRoot(entry.root)
    this.display.setRoot(entry.root)
    this.display.setMode("shaded")

    const box = new THREE.Box3().setFromObject(entry.root)
    this.section.setBounds(box)
    if (fit) this.camMgr.fitToBox(box)
    this.selection.clear()
    if (notify) this.emit()
  }

  private loadSample() {
    const { root, tree } = buildSampleAssembly()
    const entry: ModelEntry = { name: "rotary-drive-actuator.glb", root, tree }
    this.models = [entry]
    this.modelIndex = 0
    this.setActiveModel(entry)
  }

  async loadFile(file: File) {
    const { root, source } = await loadModel(file, this.cadBackend)
    const tree = buildTreeFromObject(root)
    tree.name = file.name
    root.name = file.name
    const entry: ModelEntry = { name: file.name, root, tree, source }
    this.models.push(entry)
    this.modelIndex = this.models.length - 1
    this.resetHistory()
    this.setActiveModel(entry)
  }

  nextModel() {
    if (this.models.length < 2) return
    this.modelIndex = (this.modelIndex + 1) % this.models.length
    this.resetHistory()
    this.setActiveModel(this.models[this.modelIndex])
  }

  prevModel() {
    if (this.models.length < 2) return
    this.modelIndex = (this.modelIndex - 1 + this.models.length) % this.models.length
    this.resetHistory()
    this.setActiveModel(this.models[this.modelIndex])
  }

  reload() {
    this.resetHistory()
    if (this.models.length) this.setActiveModel(this.models[this.modelIndex])
    else if (this.demoModelEnabled) this.loadSample()
    else this.emit()
  }

  // ---------- camera / views ----------
  setView(v: StandardView) {
    this.camMgr.setView(v)
  }
  setProjection(m: ProjectionMode) {
    this.camMgr.setProjection(m)
    this.emit()
  }
  getProjection(): ProjectionMode {
    return this.camMgr.projection
  }
  fit() {
    if (this.modelRoot) this.camMgr.fitToBox(new THREE.Box3().setFromObject(this.modelRoot))
  }
  getModelRoot(): THREE.Object3D | null {
    return this.modelRoot
  }
  /** Original CAD bytes for the active model, when it was loaded from a native CAD file. */
  getCanonicalSource(): CanonicalSource | undefined {
    return this.models[this.modelIndex]?.source
  }
  resetView() {
    this.fit()
    this.camMgr.setView("isometric")
  }
  toggleAutoRotate() {
    this.autoRotate = !this.autoRotate
    return this.autoRotate
  }
  nudge(dir: "up" | "down" | "left" | "right") {
    const controls = this.camMgr.controls
    const angle = 0.18
    if (dir === "left") controls.rotateLeft(angle)
    if (dir === "right") controls.rotateLeft(-angle)
    if (dir === "up") controls.rotateUp(angle)
    if (dir === "down") controls.rotateUp(-angle)
  }
  zoom(factor: number) {
    const cam = this.camMgr.active
    const controls = this.camMgr.controls
    if ((cam as THREE.OrthographicCamera).isOrthographicCamera) {
      const oc = cam as THREE.OrthographicCamera
      oc.zoom = THREE.MathUtils.clamp(oc.zoom * factor, 0.1, 10)
      oc.updateProjectionMatrix()
    } else {
      const dir = cam.position.clone().sub(controls.target)
      dir.multiplyScalar(1 / factor)
      cam.position.copy(controls.target).add(dir)
    }
  }
  toggleGrid() {
    this.grid.visible = !this.grid.visible
  }

  // ---------- selection / assembly ----------
  isSelected(id: string) {
    return this.selection.isSelected(id)
  }
  select(ids: string[]) {
    this.selection.setSelection(ids)
    this.emit()
  }
  toggleSelect(id: string) {
    this.selection.toggle(id)
    this.emit()
  }
  private removeModelAt(index: number, notify: boolean) {
    const model = this.models[index]
    if (!model) return false

    this.selection.reset()
    this.scene.remove(model.root)
    this.models.splice(index, 1)

    if (this.models.length > 0) {
      this.modelIndex = Math.min(index, this.models.length - 1)
      this.setActiveModel(this.models[this.modelIndex], true, notify)
      return true
    }

    this.modelRoot = null
    this.tree = null
    this.modelIndex = 0
    this.assembly.reset()
    this.explode.clear()
    this.display.clear()
    this.section.set({ enabled: false })
    this.measure.clear()
    if (notify) this.emit()
    return true
  }

  deleteCurrentModel() {
    const deletedIndex = this.modelIndex
    const model = this.models[deletedIndex]
    if (!model) return
    const before = this.captureModelState()

    this.removeModelAt(deletedIndex, false)
    const after = this.modelRoot ? this.captureModelState() : null

    this.recordHistory(
      `Delete model: ${model.name}`,
      () => {
        this.models.splice(Math.min(deletedIndex, this.models.length), 0, model)
        this.modelIndex = deletedIndex
        this.setActiveModel(model, true, false)
        this.restoreModelState(before)
      },
      () => {
        this.removeModelAt(deletedIndex, false)
        if (after && this.modelRoot) this.restoreModelState(after)
      },
    )
    this.emit()
  }

  clearSelection() {
    this.selection.clear()
    this.emit()
  }
  hideSelected() {
    const selected = this.selection.getSelected()
    if (!selected.length) return
    const before = this.captureAssemblyState()
    this.assembly.hide(selected)
    this.selection.clear()
    const after = this.captureAssemblyState()
    if (!this.sameAssemblyMutation(before, after)) {
      this.recordHistory(
        `Hide ${selected.length} item${selected.length === 1 ? "" : "s"}`,
        () => this.restoreAssemblyState(before),
        () => this.restoreAssemblyState(after),
      )
    }
    this.emit()
  }
  deleteSelected() {
    const selected = this.selection.getSelected()
    const rootId = this.tree?.objectId
    const targets = selected.filter((id) => id !== rootId)
    if (targets.length === 0) return

    const before = this.captureAssemblyState()
    const items = this.assembly.removeWithRestore(targets)
    if (!items.length) return
    const removed = new Set<string>()
    items.forEach((item) => this.collectAssemblyIds(item.node, removed))
    this.selection.remove([...removed])
    this.updateSectionBounds()
    const after = this.captureAssemblyState()
    const label = `Delete ${items.length} assembly item${items.length === 1 ? "" : "s"}`

    this.recordHistory(
      label,
      () => {
        this.assembly.restore(items, before.hiddenIds, before.isolatedIds)
        this.selection.setSelection(before.selectedIds)
        this.updateSectionBounds()
      },
      () => {
        this.assembly.removeWithRestore(items.map((item) => item.node.objectId))
        this.assembly.restoreState(after.hiddenIds, after.isolatedIds)
        this.selection.setSelection(after.selectedIds)
        this.updateSectionBounds()
      },
    )
    this.emit()
  }
  toggleVisibility(uuid: string) {
    const before = this.captureAssemblyState()
    this.assembly.toggleVisibility(uuid)
    const after = this.captureAssemblyState()
    if (!this.sameAssemblyMutation(before, after)) {
      const label = "Toggle visibility"
      this.recordHistory(
        label,
        () => this.restoreAssemblyState(before),
        () => this.restoreAssemblyState(after),
      )
    }
    this.emit()
  }
  isolate(ids?: string[]) {
    const target = ids ?? this.selection.getSelected()
    if (!target.length) return
    const before = this.captureAssemblyState()
    this.assembly.isolate(target)
    const after = this.captureAssemblyState()
    if (!this.sameAssemblyMutation(before, after)) {
      this.recordHistory(
        `Isolate ${target.length} item${target.length === 1 ? "" : "s"}`,
        () => this.restoreAssemblyState(before),
        () => this.restoreAssemblyState(after),
      )
    }
    this.emit()
  }
  showAll() {
    const before = this.captureAssemblyState()
    this.assembly.showAll()
    const after = this.captureAssemblyState()
    if (!this.sameAssemblyMutation(before, after)) {
      this.recordHistory(
        "Show all",
        () => this.restoreAssemblyState(before),
        () => this.restoreAssemblyState(after),
      )
    }
    this.emit()
  }
  zoomToSelected() {
    const sel = this.selection.getSelected()
    const box = this.assembly.getBoundingBox(sel.length ? sel : [])
    if (box) this.camMgr.focusBox(box)
  }

  // ---------- explode ----------
  setExplode(amount: number) {
    const before = this.explode.getAmount()
    if (Math.abs(before - amount) < 0.0001) return
    this.explode.setAmount(amount)
    const after = this.explode.getAmount()
    this.recordHistory(
      after === 0 ? "Collapse model" : "Set explode amount",
      () => this.explode.setAmount(before),
      () => this.explode.setAmount(after),
    )
    this.emit()
  }
  resetExplode() {
    this.setExplode(0)
  }

  // ---------- section ----------
  setSection(opts: Partial<{ enabled: boolean; axis: SectionAxis; position: number; flip: boolean; cap: boolean; opacity: number }>) {
    const before = {
      enabled: this.section.enabled,
      axis: this.section.axis,
      position: this.section.position,
      flip: this.section.flip,
      cap: this.section.cap,
      opacity: this.section.opacity,
    }
    this.section.set(opts)
    const after = {
      enabled: this.section.enabled,
      axis: this.section.axis,
      position: this.section.position,
      flip: this.section.flip,
      cap: this.section.cap,
      opacity: this.section.opacity,
    }
    if (JSON.stringify(before) === JSON.stringify(after)) return
    const key = Object.keys(opts)[0]
    this.recordHistory(
      key ? `Change section ${key}` : "Change section",
      () => this.section.set(before),
      () => this.section.set(after),
    )
    this.emit()
  }
  resetSection() {
    this.setSection({ enabled: false, axis: "x", position: 0.5, flip: false, cap: true, opacity: 0.6 })
  }

  // ---------- display ----------
  setDisplayMode(mode: DisplayMode) {
    if (this.display.mode === mode) return
    const before = this.display.mode
    this.selection.setSelection(this.selection.getSelected())
    this.display.setMode(mode)
    this.selection.refresh()
    this.recordHistory(
      `Display: ${mode}`,
      () => {
        this.selection.setSelection(this.selection.getSelected())
        this.display.setMode(before)
        this.selection.refresh()
      },
      () => {
        this.selection.setSelection(this.selection.getSelected())
        this.display.setMode(mode)
        this.selection.refresh()
      },
    )
    this.emit()
  }

  // ---------- measure ----------
  setMeasureActive(active: boolean) {
    this.measure.setActive(active)
    this.emit()
  }
  setMeasureMode(mode: MeasureMode) {
    this.measure.setMode(mode)
    this.emit()
  }
  clearMeasurements() {
    if (!this.measure.measurements.length) return
    const before = this.measure.getSnapshot()
    this.measure.clear()
    const after = this.measure.getSnapshot()
    this.recordHistory(
      "Clear measurements",
      () => this.measure.restoreSnapshot(before),
      () => this.measure.restoreSnapshot(after),
    )
    this.emit()
  }

  // ---------- events ----------
  private bindEvents() {
    const el = this.renderer.domElement
    el.addEventListener("pointerdown", this.handlePointerDown)
    el.addEventListener("pointermove", this.handlePointerMove)
    el.addEventListener("pointerup", this.handlePointerUp)
    el.addEventListener("dblclick", this.handleDblClick)
    el.addEventListener("contextmenu", this.handleContextMenu)
  }
  private unbindEvents() {
    const el = this.renderer.domElement
    el.removeEventListener("pointerdown", this.handlePointerDown)
    el.removeEventListener("pointermove", this.handlePointerMove)
    el.removeEventListener("pointerup", this.handlePointerUp)
    el.removeEventListener("dblclick", this.handleDblClick)
    el.removeEventListener("contextmenu", this.handleContextMenu)
  }

  private setPointer(e: PointerEvent | MouseEvent) {
    const rect = this.renderer.domElement.getBoundingClientRect()
    this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
    this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1
  }

  private raycast(): THREE.Intersection | null {
    if (!this.modelRoot) return null
    this.raycaster.setFromCamera(this.pointer, this.camMgr.active)
    const hits = this.raycaster.intersectObject(this.modelRoot, true)
    for (const h of hits) {
      if (h.object.userData.__ignore) continue
      if (!h.object.visible) continue
      // respect clipping plane
      if (this.section.enabled) {
        if (this.section.plane.distanceToPoint(h.point) < 0) continue
      }
      return h
    }
    return null
  }

  private handlePointerDown = (e: PointerEvent) => {
    this.downPos.set(e.clientX, e.clientY)
    this.downButton = e.button
    this.moved = false
  }

  private handlePointerMove = (e: PointerEvent) => {
    if (this.downButton !== -1 && this.downPos.distanceTo(new THREE.Vector2(e.clientX, e.clientY)) > 4) {
      this.moved = true
    }
    if (this.measure.active) return
    // hover highlight (throttled by rAF via direct call is fine, raycast is cheap here)
    this.setPointer(e)
    const hit = this.raycast()
    const part = hit ? this.selection.resolvePart(hit.object) : null
    this.selection.setHover(part ? part.uuid : null)
  }

  private handlePointerUp = (e: PointerEvent) => {
    const wasClick = !this.moved
    const button = this.downButton
    this.downButton = -1
    if (!wasClick) return
    this.setPointer(e)

    if (button === 2) return // context menu handled separately

    if (button === 0) {
      const hit = this.raycast()
      if (this.measure.active) {
        if (hit) {
          const before = this.measure.getSnapshot()
          const part = this.selection.resolvePart(hit.object)
          const completed = this.measure.addPoint(hit.point.clone(), part)
          if (completed) {
            const after = this.measure.getSnapshot()
            this.recordHistory(
              `Measure ${completed.mode}`,
              () => this.measure.restoreSnapshot(before),
              () => this.measure.restoreSnapshot(after),
            )
          }
          this.emit()
        }
        return
      }
      const part = hit ? this.selection.resolvePart(hit.object) : null
      if (part) {
        if (e.shiftKey || e.ctrlKey || e.metaKey) this.selection.toggle(part.uuid)
        else this.selection.setSelection([part.uuid])
      } else {
        this.selection.clear()
      }
      this.emit()
    }
  }

  private handleDblClick = (e: MouseEvent) => {
    this.setPointer(e)
    const hit = this.raycast()
    if (hit) {
      const part = this.selection.resolvePart(hit.object)
      if (part) {
        const box = new THREE.Box3().setFromObject(part)
        this.camMgr.focusBox(box)
      }
    }
  }

  private handleContextMenu = (e: MouseEvent) => {
    e.preventDefault()
    this.setPointer(e)
    const hit = this.raycast()
    const part = hit ? this.selection.resolvePart(hit.object) : null
    if (part && !this.selection.isSelected(part.uuid)) {
      this.selection.setSelection([part.uuid])
      this.emit()
    }
    this.contextMenuListener?.({ x: e.clientX, y: e.clientY, partId: part ? part.uuid : null })
  }

  // ---------- render loop ----------
  private animate = () => {
    this.rafId = requestAnimationFrame(this.animate)
    const dt = Math.min(this.clock.getDelta(), 0.1)

    if (this.autoRotate) this.camMgr.controls.autoRotate = true
    else this.camMgr.controls.autoRotate = false
    this.camMgr.controls.autoRotateSpeed = 1.2

    this.camMgr.update(dt)
    this.explode.update(dt)

    const cam = this.camMgr.active
    this.renderer.clear()
    const w = this.container.clientWidth
    const h = this.container.clientHeight
    this.renderer.setViewport(0, 0, w, h)
    this.renderer.setScissor(0, 0, w, h)
    this.renderer.setScissorTest(false)
    this.renderer.render(this.scene, cam)

    // axis indicator (bottom-left corner)
    const size = 96
    this.axisHelper.quaternion.copy(cam.quaternion).invert()
    this.renderer.clearDepth()
    this.renderer.setScissorTest(true)
    this.renderer.setScissor(16, 16, size, size)
    this.renderer.setViewport(16, 16, size, size)
    this.renderer.render(this.axisScene, this.axisCamera)
    this.renderer.setScissorTest(false)
  }

  // ---------- state snapshot ----------
  getProperties() {
    const sel = this.selection.getSelected()
    if (sel.length !== 1) return null
    return this.assembly.computeProperties(sel[0])
  }

  private emit() {
    if (!this.stateListener) return
    const s = this.section
    const state: ViewerState = {
      tree: this.tree,
      selectedIds: this.selection.getSelected(),
      hiddenIds: [...this.assembly.hidden],
      isolatedIds: [...this.assembly.isolated],
      projection: this.camMgr.projection,
      displayMode: this.display.mode,
      explode: this.explode.getAmount(),
      section: {
        enabled: s.enabled,
        axis: s.axis,
        position: s.position,
        flip: s.flip,
        cap: s.cap,
        opacity: s.opacity,
      },
      measure: {
        active: this.measure.active,
        mode: this.measure.mode,
        measurements: [...this.measure.measurements],
      },
      modelName: this.models[this.modelIndex]?.name ?? "No model",
      modelIndex: this.modelIndex,
      modelCount: this.models.length,
      properties: this.getProperties(),
      history: {
        entries: this.historyCommands.map(({ id, label, timestamp }) => ({ id, label, timestamp })),
        cursor: this.historyCursor,
        canUndo: this.historyCursor > 0,
        canRedo: this.historyCursor < this.historyCommands.length,
      },
    }
    this.stateListener(state)
  }
}
