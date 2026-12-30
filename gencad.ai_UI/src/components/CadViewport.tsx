import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { CadPart, NamedView, PlaneVisibility, ShadingMode } from '../types/cad';
import { buildPartGeometry } from '../utils/cadGeometry';
import { exportGroupToStl } from '../utils/exportCad';

export interface CadViewportHandle {
  setView: (view: NamedView) => void;
  fitView: () => void;
  captureSnapshot: () => string | null;
  exportStl: (fileName: string) => void;
}

interface CadViewportProps {
  parts: CadPart[];
  planes: PlaneVisibility;
  showGrid: boolean;
  shadingMode: ShadingMode;
  selectedPartId: string | null;
  onSelectPart: (partId: string | null, label: string) => void;
  isOrthographic: boolean;
}

const VIEW_VECTORS: Record<NamedView, [number, number, number]> = {
  isometric: [-14, 15, 22],
  front: [0, 5, 26],
  back: [0, 5, -26],
  top: [0, 28, 0.01],
  bottom: [0, -24, 0.01],
  left: [-26, 5, 0],
  right: [26, 5, 0],
};

function disposeObjectTree(root: THREE.Object3D) {
  root.traverse((obj) => {
    if (obj instanceof THREE.Mesh || obj instanceof THREE.LineSegments) {
      obj.geometry?.dispose();
      const mat = obj.material;
      if (Array.isArray(mat)) mat.forEach((m) => m.dispose());
      else mat?.dispose();
    }
  });
}

export const CadViewport = forwardRef<CadViewportHandle, CadViewportProps>(function CadViewport(
  { parts, planes, showGrid, shadingMode, selectedPartId, onSelectPart, isOrthographic },
  ref
) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const cubeRef = useRef<HTMLDivElement | null>(null);
  const partsGroupRef = useRef<THREE.Group | null>(null);
  const planesGroupRef = useRef<THREE.Group | null>(null);
  const gridRef = useRef<THREE.GridHelper | null>(null);
  const activeCameraRef = useRef<THREE.PerspectiveCamera | THREE.OrthographicCamera | null>(null);
  const perspCameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const orthoCameraRef = useRef<THREE.OrthographicCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const requestRenderRef = useRef<() => void>(() => {});
  const onSelectPartRef = useRef(onSelectPart);
  onSelectPartRef.current = onSelectPart;

  const camTargetPosRef = useRef<THREE.Vector3 | null>(null);
  const camTargetLookRef = useRef<THREE.Vector3 | null>(null);
  const [hoveredViewCube, setHoveredViewCube] = useState<NamedView | null>(null);

  // Sync camera transition helper
  const moveToView = (view: NamedView) => {
    const group = partsGroupRef.current;
    const center = new THREE.Vector3(0, 5, 0);
    let radius = 10;

    if (group && group.children.length > 0) {
      const box = new THREE.Box3().setFromObject(group);
      if (!box.isEmpty()) {
        box.getCenter(center);
        const size = new THREE.Vector3();
        box.getSize(size);
        radius = Math.max(size.x, size.y, size.z, 6);
      }
    }

    const baseVec = VIEW_VECTORS[view];
    const dir = new THREE.Vector3(baseVec[0], baseVec[1], baseVec[2]).normalize();
    const dist = Math.max(radius * 2.25, 18);
    camTargetLookRef.current = center.clone();
    camTargetPosRef.current = center.clone().addScaledVector(dir, dist);
    requestRenderRef.current();
  };

  useImperativeHandle(ref, () => ({
    setView: (view: NamedView) => moveToView(view),
    fitView: () => moveToView('isometric'),
    captureSnapshot: () => {
      const renderer = rendererRef.current;
      const scene = sceneRef.current;
      const camera = activeCameraRef.current;
      if (!renderer || !scene || !camera) return null;
      renderer.render(scene, camera);
      return renderer.domElement.toDataURL('image/png');
    },
    exportStl: (fileName: string) => {
      if (!partsGroupRef.current) return;
      exportGroupToStl(partsGroupRef.current, fileName);
    },
  }));

  // Initialize Three.js once
  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const isSoftwareGl = (() => {
      const gl = document.createElement('canvas').getContext('webgl2');
      if (!gl) return true;
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      const param = ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER;
      const gpu = String(gl.getParameter(param));
      gl.getExtension('WEBGL_lose_context')?.loseContext();
      return /SwiftShader|llvmpipe|softpipe|Software|Basic Render/i.test(gpu);
    })();

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x161719);
    sceneRef.current = scene;

    const width = Math.max(container.clientWidth, 1);
    const height = Math.max(container.clientHeight, 1);
    const aspect = width / height;

    const perspCam = new THREE.PerspectiveCamera(36, aspect, 0.1, 500);
    perspCam.position.set(-14, 14, 22);
    perspCameraRef.current = perspCam;

    const frustum = 22;
    const orthoCam = new THREE.OrthographicCamera(
      (-frustum * aspect) / 2,
      (frustum * aspect) / 2,
      frustum / 2,
      -frustum / 2,
      0.1,
      500
    );
    orthoCam.position.copy(perspCam.position);
    orthoCameraRef.current = orthoCam;
    activeCameraRef.current = perspCam;

    const renderer = new THREE.WebGLRenderer({
      antialias: !isSoftwareGl,
      powerPreference: 'high-performance',
    });
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.setPixelRatio(isSoftwareGl ? 1 : Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);
    renderer.shadowMap.enabled = false;
    rendererRef.current = renderer;

    container.appendChild(renderer.domElement);

    // Procedural studio reflections via RoomEnvironment
    const pmrem = new THREE.PMREMGenerator(renderer);
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = envTex;
    pmrem.dispose();

    // Crisp CAD three-point lighting rig matching the reference flat-top / shaded-front contrast
    const hemiLight = new THREE.HemisphereLight(0xf6f8fc, 0x3b4048, 0.95);
    scene.add(hemiLight);

    const topKey = new THREE.DirectionalLight(0xffffff, 2.1);
    topKey.position.set(12, 34, 10);
    scene.add(topKey);

    const frontFill = new THREE.DirectionalLight(0xd9e0eb, 0.85);
    frontFill.position.set(-18, 8, 22);
    scene.add(frontFill);

    const rimLight = new THREE.DirectionalLight(0xbcc8dc, 0.55);
    rimLight.position.set(18, 10, -24);
    scene.add(rimLight);

    // Reference planes group (XZ Front blue, XY Top red, YZ Side green)
    const planesGroup = new THREE.Group();
    planesGroup.userData.isHelper = true;
    const planeSize = 18;
    const planeDefs: { key: 'xz' | 'xy' | 'yz'; color: number; rot: [number, number, number]; pos: [number, number, number] }[] = [
      { key: 'xz', color: 0x3b82f6, rot: [0, 0, 0], pos: [0, 5, 0] },
      { key: 'xy', color: 0xef4444, rot: [-Math.PI / 2, 0, 0], pos: [0, 0.01, 0] },
      { key: 'yz', color: 0x22c55e, rot: [0, Math.PI / 2, 0], pos: [0, 5, 0] },
    ];
    for (const def of planeDefs) {
      const geo = new THREE.PlaneGeometry(planeSize, planeSize);
      const mat = new THREE.MeshBasicMaterial({
        color: def.color,
        transparent: true,
        opacity: 0.09,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.rotation.set(def.rot[0], def.rot[1], def.rot[2]);
      mesh.position.set(def.pos[0], def.pos[1], def.pos[2]);
      mesh.name = `plane_${def.key}`;
      mesh.userData.isHelper = true;

      const border = new THREE.LineSegments(
        new THREE.EdgesGeometry(geo),
        new THREE.LineBasicMaterial({ color: def.color, transparent: true, opacity: 0.6 })
      );
      mesh.add(border);
      mesh.visible = false;
      planesGroup.add(mesh);
    }
    scene.add(planesGroup);
    planesGroupRef.current = planesGroup;

    // Subtle CAD floor grid (hidden by default to match clean reference screenshot)
    const grid = new THREE.GridHelper(32, 32, 0x2d323b, 0x22252b);
    grid.position.y = -0.01;
    grid.visible = false;
    scene.add(grid);
    gridRef.current = grid;

    // Main parts group
    const partsGroup = new THREE.Group();
    scene.add(partsGroup);
    partsGroupRef.current = partsGroup;

    // Controls
    const controls = new OrbitControls(perspCam, renderer.domElement);
    controls.enableDamping = !isSoftwareGl;
    controls.dampingFactor = 0.07;
    controls.target.set(0, 5, 0);
    controls.minDistance = 4;
    controls.maxDistance = 120;
    controls.update();
    controlsRef.current = controls;

    // Reusable math helpers for zero GC in render loop
    const _invQuat = new THREE.Quaternion();
    const _mat4 = new THREE.Matrix4();

    let frameId = 0;
    let renderBusy = false;
    let renderDirty = false;
    let lastTime = performance.now();

    function afterDraw(cb: () => void) {
      const gl = renderer.getContext() as WebGL2RenderingContext;
      const sync = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
      const poll = () => {
        const state = sync && gl.getSyncParameter(sync, gl.SYNC_STATUS);
        if (state === gl.UNSIGNALED) {
          frameId = window.setTimeout(poll, 5);
        } else {
          gl.deleteSync(sync);
          frameId = window.setTimeout(cb, 80);
        }
      };
      frameId = window.setTimeout(poll, 5);
    }

    function updateViewCube() {
      const el = cubeRef.current;
      const cam = activeCameraRef.current;
      if (!el || !cam) return;
      _invQuat.copy(cam.quaternion).invert();
      _mat4.makeRotationFromQuaternion(_invQuat);
      const e = _mat4.elements;
      // Match CSS matrix3d with inverted Y screen coordinate convention
      el.style.transform = `matrix3d(${e[0]},${-e[1]},${e[2]},0,${-e[4]},${e[5]},${-e[6]},0,${e[8]},${-e[9]},${e[10]},0,0,0,0,1)`;
    }

    function requestRender() {
      if (renderBusy) {
        renderDirty = true;
        return;
      }
      renderBusy = true;
      frameId = requestAnimationFrame((now) => {
        renderDirty = false;
        const delta = Math.min((now - lastTime) / 1000, 0.05);
        lastTime = now;

        const cam = activeCameraRef.current!;
        let keepAnimating = false;

        if (camTargetPosRef.current && camTargetLookRef.current) {
          if (isSoftwareGl) {
            cam.position.copy(camTargetPosRef.current);
            controls.target.copy(camTargetLookRef.current);
            camTargetPosRef.current = null;
            camTargetLookRef.current = null;
          } else {
            cam.position.x = THREE.MathUtils.damp(cam.position.x, camTargetPosRef.current.x, 9, delta);
            cam.position.y = THREE.MathUtils.damp(cam.position.y, camTargetPosRef.current.y, 9, delta);
            cam.position.z = THREE.MathUtils.damp(cam.position.z, camTargetPosRef.current.z, 9, delta);
            controls.target.x = THREE.MathUtils.damp(controls.target.x, camTargetLookRef.current.x, 9, delta);
            controls.target.y = THREE.MathUtils.damp(controls.target.y, camTargetLookRef.current.y, 9, delta);
            controls.target.z = THREE.MathUtils.damp(controls.target.z, camTargetLookRef.current.z, 9, delta);

            if (
              cam.position.distanceTo(camTargetPosRef.current) < 0.05 &&
              controls.target.distanceTo(camTargetLookRef.current) < 0.05
            ) {
              cam.position.copy(camTargetPosRef.current);
              controls.target.copy(camTargetLookRef.current);
              camTargetPosRef.current = null;
              camTargetLookRef.current = null;
            } else {
              keepAnimating = true;
            }
          }
        }

        const dampingMoved = controls.update();
        if (dampingMoved && !isSoftwareGl) keepAnimating = true;

        updateViewCube();
        renderer.render(scene, cam);

        const done = () => {
          renderBusy = false;
          if (renderDirty || keepAnimating) requestRender();
        };
        if (isSoftwareGl) afterDraw(done);
        else done();
      });
    }

    requestRenderRef.current = requestRender;

    controls.addEventListener('start', () => {
      camTargetPosRef.current = null;
      camTargetLookRef.current = null;
    });
    controls.addEventListener('change', requestRender);

    // Raycast selection on pointer click (distinguish drag vs click)
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    let downX = 0;
    let downY = 0;

    const onPointerDown = (e: PointerEvent) => {
      downX = e.clientX;
      downY = e.clientY;
    };

    const onPointerUp = (e: PointerEvent) => {
      if (Math.hypot(e.clientX - downX, e.clientY - downY) > 5) return;
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      const cam = activeCameraRef.current;
      if (!cam) return;
      raycaster.setFromCamera(pointer, cam);
      const hits = raycaster.intersectObjects(partsGroup.children, false);
      if (hits.length > 0) {
        const hitMesh = hits[0].object;
        const pid = hitMesh.userData.partId as string | undefined;
        const pname = (hitMesh.userData.partName as string | undefined) || 'Solid';
        if (pid) onSelectPartRef.current(pid, pname);
      } else {
        onSelectPartRef.current(null, 'No selection');
      }
    };

    renderer.domElement.addEventListener('pointerdown', onPointerDown);
    renderer.domElement.addEventListener('pointerup', onPointerUp);

    const onResize = () => {
      const w = Math.max(container.clientWidth, 1);
      const h = Math.max(container.clientHeight, 1);
      const a = w / h;
      perspCam.aspect = a;
      perspCam.updateProjectionMatrix();
      orthoCam.left = (-frustum * a) / 2;
      orthoCam.right = (frustum * a) / 2;
      orthoCam.top = frustum / 2;
      orthoCam.bottom = -frustum / 2;
      orthoCam.updateProjectionMatrix();
      renderer.setSize(w, h);
      requestRender();
    };

    const resizeObserver = new ResizeObserver(onResize);
    resizeObserver.observe(container);

    if (!isSoftwareGl) {
      renderer.compile(scene, perspCam);
    }
    requestRender();

    return () => {
      cancelAnimationFrame(frameId);
      clearTimeout(frameId);
      resizeObserver.disconnect();
      renderer.domElement.removeEventListener('pointerdown', onPointerDown);
      renderer.domElement.removeEventListener('pointerup', onPointerUp);
      controls.dispose();
      disposeObjectTree(scene);
      envTex.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, []);

  // Switch Perspective <-> Orthographic
  useEffect(() => {
    const persp = perspCameraRef.current;
    const ortho = orthoCameraRef.current;
    const controls = controlsRef.current;
    if (!persp || !ortho || !controls) return;
    const prev = activeCameraRef.current || persp;
    const next = isOrthographic ? ortho : persp;
    next.position.copy(prev.position);
    next.quaternion.copy(prev.quaternion);
    activeCameraRef.current = next;
    controls.object = next;
    controls.update();
    requestRenderRef.current();
  }, [isOrthographic]);

  // Toggle datum planes and grid
  useEffect(() => {
    const pg = planesGroupRef.current;
    if (pg) {
      pg.children.forEach((child) => {
        if (child.name === 'plane_xz') child.visible = planes.xz;
        if (child.name === 'plane_xy') child.visible = planes.xy;
        if (child.name === 'plane_yz') child.visible = planes.yz;
      });
    }
    if (gridRef.current) {
      gridRef.current.visible = showGrid;
    }
    requestRenderRef.current();
  }, [planes, showGrid]);

  // Rebuild CAD geometry whenever parts, shading, or selection changes
  useEffect(() => {
    const group = partsGroupRef.current;
    if (!group) return;

    disposeObjectTree(group);
    group.clear();

    for (const part of parts) {
      if (part.visible === false) continue;
      const geom = buildPartGeometry(part);
      const isSelected = selectedPartId === part.id;

      let mat: THREE.Material;
      if (shadingMode === 'wireframe') {
        mat = new THREE.MeshBasicMaterial({
          color: isSelected ? 0x10b981 : 0xb8bec8,
          wireframe: true,
        });
      } else if (shadingMode === 'metallic') {
        mat = new THREE.MeshPhysicalMaterial({
          color: new THREE.Color(part.color || '#aeb4be'),
          metalness: Math.max(0.75, part.metalness ?? 0.8),
          roughness: Math.min(0.32, part.roughness ?? 0.28),
          clearcoat: 0.15,
          emissive: isSelected ? new THREE.Color(0x0b3d2d) : new THREE.Color(0x000000),
          emissiveIntensity: isSelected ? 0.55 : 0,
        });
      } else {
        // Default CAD shading matching reference screenshot: bright top face, matte neutral sides, crisp dark edges
        mat = new THREE.MeshStandardMaterial({
          color: new THREE.Color(part.color || '#c4c7ce'),
          metalness: Math.min(0.18, part.metalness ?? 0.08),
          roughness: Math.max(0.62, part.roughness ?? 0.72),
          flatShading: true,
          emissive: isSelected ? new THREE.Color(0x0e4f3b) : new THREE.Color(0x000000),
          emissiveIntensity: isSelected ? 0.45 : 0,
        });
      }

      const mesh = new THREE.Mesh(geom, mat);
      mesh.position.set(part.position[0], part.position[1], part.position[2]);
      mesh.rotation.set(
        THREE.MathUtils.degToRad(part.rotation[0]),
        THREE.MathUtils.degToRad(part.rotation[1]),
        THREE.MathUtils.degToRad(part.rotation[2])
      );
      mesh.userData.partId = part.id;
      mesh.userData.partName = part.name;

      // Crisp CAD silhouette/crease edges
      if (shadingMode !== 'wireframe') {
        const edgeGeo = new THREE.EdgesGeometry(geom, 20);
        const edgeMat = new THREE.LineBasicMaterial({
          color: isSelected ? 0x10b981 : shadingMode === 'metallic' ? 0x262930 : 0x0b0c0e,
          transparent: true,
          opacity: isSelected ? 0.95 : shadingMode === 'metallic' ? 0.5 : 0.92,
        });
        const edges = new THREE.LineSegments(edgeGeo, edgeMat);
        edges.userData.isHelper = true;
        mesh.add(edges);
      }

      group.add(mesh);
    }

    requestRenderRef.current();
  }, [parts, shadingMode, selectedPartId]);

  const faceClass =
    'absolute w-[52px] h-[52px] flex items-center justify-center text-[10px] font-semibold tracking-tight select-none cursor-pointer border border-[#5f646d] transition-colors';

  return (
    <div className="relative w-full h-full overflow-hidden bg-[#161719]">
      {/* Isolated WebGL mount container */}
      <div ref={mountRef} className="w-full h-full cursor-grab active:cursor-grabbing" />

      {/* Interactive 3D View Cube (bottom-right, solid colors without backdrop-filter over WebGL) */}
      <div
        className="absolute bottom-4 right-5 w-[72px] h-[72px] flex items-center justify-center select-none"
        style={{ perspective: '260px' }}
        title="Click a face to snap view"
      >
        <div
          ref={cubeRef}
          className="relative w-[52px] h-[52px]"
          style={{ transformStyle: 'preserve-3d' }}
        >
          {(
            [
              { view: 'front', label: 'Front', transform: 'translateZ(26px)' },
              { view: 'back', label: 'Back', transform: 'rotateY(180deg) translateZ(26px)' },
              { view: 'right', label: 'Right', transform: 'rotateY(90deg) translateZ(26px)' },
              { view: 'left', label: 'Left', transform: 'rotateY(-90deg) translateZ(26px)' },
              { view: 'top', label: 'Top', transform: 'rotateX(90deg) translateZ(26px)' },
              { view: 'bottom', label: 'Bot', transform: 'rotateX(-90deg) translateZ(26px)' },
            ] as const
          ).map((f) => (
            <button
              key={f.view}
              type="button"
              onClick={() => moveToView(f.view)}
              onMouseEnter={() => setHoveredViewCube(f.view)}
              onMouseLeave={() => setHoveredViewCube(null)}
              style={{ transform: f.transform, backfaceVisibility: 'hidden' }}
              className={`${faceClass} ${
                hoveredViewCube === f.view
                  ? 'bg-[#10b981] text-[#051a12] border-[#10b981]'
                  : 'bg-[#2a2c31]/92 text-[#d9dde3] hover:bg-[#3c4048]'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
});
