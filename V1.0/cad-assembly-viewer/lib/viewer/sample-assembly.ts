import * as THREE from "three"
import type { AssemblyNode } from "./types"

export interface BuiltAssembly {
  root: THREE.Group
  tree: AssemblyNode
}

const MATERIALS = {
  steel: new THREE.MeshStandardMaterial({ color: 0x9aa3ad, metalness: 0.85, roughness: 0.35 }),
  darkSteel: new THREE.MeshStandardMaterial({ color: 0x5c636c, metalness: 0.9, roughness: 0.4 }),
  brass: new THREE.MeshStandardMaterial({ color: 0xc9a24b, metalness: 0.8, roughness: 0.35 }),
  aluminum: new THREE.MeshStandardMaterial({ color: 0xc4cad2, metalness: 0.7, roughness: 0.5 }),
  redAnodized: new THREE.MeshStandardMaterial({ color: 0xd93838, metalness: 0.5, roughness: 0.45 }),
  black: new THREE.MeshStandardMaterial({ color: 0x2a2d31, metalness: 0.6, roughness: 0.6 }),
}

type MatKey = keyof typeof MATERIALS

const MATERIAL_LABEL: Record<MatKey, string> = {
  steel: "Stainless Steel 304",
  darkSteel: "Cast Steel",
  brass: "Brass C360",
  aluminum: "Aluminum 6061-T6",
  redAnodized: "Aluminum (Red Anodized)",
  black: "Nylon 66 (Black)",
}

let idCounter = 0
function uid(prefix: string) {
  idCounter += 1
  return `${prefix}-${idCounter}`
}

/** Build a gear as a hub cylinder plus a ring of trapezoidal teeth. Reuses tooth geometry. */
function makeGear(radius: number, thickness: number, teeth: number, mat: THREE.Material): THREE.Group {
  const g = new THREE.Group()
  const body = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, thickness, 48), mat)
  body.rotation.x = Math.PI / 2
  g.add(body)
  const bore = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.25, radius * 0.25, thickness * 1.1, 24), MATERIALS.black)
  bore.rotation.x = Math.PI / 2
  g.add(bore)

  const toothGeo = new THREE.BoxGeometry(radius * 0.22, thickness, radius * 0.28)
  for (let i = 0; i < teeth; i++) {
    const a = (i / teeth) * Math.PI * 2
    const tooth = new THREE.Mesh(toothGeo, mat)
    tooth.position.set(Math.cos(a) * radius, Math.sin(a) * radius, 0)
    tooth.rotation.z = a
    g.add(tooth)
  }
  return g
}

interface PartOptions {
  material: MatKey
  partNumber: string
  explode: THREE.Vector3
}

function registerPart(object: THREE.Object3D, name: string, opts: PartOptions): AssemblyNode {
  object.name = name
  object.userData.isPart = true
  object.userData.partNumber = opts.partNumber
  object.userData.material = MATERIAL_LABEL[opts.material]
  object.userData.explodeDir = opts.explode.clone()
  object.userData.originalPosition = object.position.clone()
  object.traverse((c) => {
    c.castShadow = true
    c.receiveShadow = true
  })
  return {
    id: uid("node"),
    name,
    objectId: object.uuid,
    isPart: true,
    children: [],
    meta: { partNumber: opts.partNumber, material: MATERIAL_LABEL[opts.material] },
  }
}

/** Builds a "Rotary Drive Actuator" assembly with 15 parts across 4 sub-assemblies. */
export function buildSampleAssembly(): BuiltAssembly {
  idCounter = 0
  const root = new THREE.Group()
  root.name = "Rotary Drive Actuator"

  const rootNode: AssemblyNode = {
    id: uid("node"),
    name: "Rotary Drive Actuator",
    objectId: root.uuid,
    isPart: false,
    children: [],
  }

  // --- Base plate ---
  const base = new THREE.Mesh(new THREE.BoxGeometry(9, 0.6, 7), MATERIALS.aluminum)
  base.position.set(0, -0.3, 0)
  root.add(base)
  rootNode.children.push(registerPart(base, "Base Plate", { material: "aluminum", partNumber: "RDA-1000", explode: new THREE.Vector3(0, -1, 0) }))

  // --- Housing sub-assembly ---
  const housing = new THREE.Group()
  housing.name = "Housing Assembly"
  root.add(housing)
  const housingNode: AssemblyNode = { id: uid("node"), name: "Housing Assembly", objectId: housing.uuid, isPart: false, children: [] }
  rootNode.children.push(housingNode)

  const housingBody = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 2.6, 3, 48, 1, true), MATERIALS.darkSteel)
  housingBody.position.set(0, 1.5, 0)
  housing.add(housingBody)
  housingNode.children.push(registerPart(housingBody, "Housing Body", { material: "darkSteel", partNumber: "RDA-2001", explode: new THREE.Vector3(-1, 0, 0) }))

  const housingFloor = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 2.6, 0.3, 48), MATERIALS.darkSteel)
  housingFloor.position.set(0, 0.15, 0)
  housing.add(housingFloor)
  housingNode.children.push(registerPart(housingFloor, "Housing Floor", { material: "darkSteel", partNumber: "RDA-2002", explode: new THREE.Vector3(0, -0.6, -1) }))

  const bearingRing = new THREE.Mesh(new THREE.TorusGeometry(2.1, 0.28, 16, 48), MATERIALS.steel)
  bearingRing.rotation.x = Math.PI / 2
  bearingRing.position.set(0, 3.05, 0)
  housing.add(bearingRing)
  housingNode.children.push(registerPart(bearingRing, "Bearing Ring", { material: "steel", partNumber: "RDA-2003", explode: new THREE.Vector3(0, 0.6, 1) }))

  const cover = new THREE.Mesh(new THREE.CylinderGeometry(2.75, 2.75, 0.5, 48), MATERIALS.redAnodized)
  cover.position.set(0, 3.4, 0)
  housing.add(cover)
  housingNode.children.push(registerPart(cover, "Housing Cover", { material: "redAnodized", partNumber: "RDA-2004", explode: new THREE.Vector3(0, 1.4, 0) }))

  // --- Drive sub-assembly ---
  const drive = new THREE.Group()
  drive.name = "Drive Assembly"
  root.add(drive)
  const driveNode: AssemblyNode = { id: uid("node"), name: "Drive Assembly", objectId: drive.uuid, isPart: false, children: [] }
  rootNode.children.push(driveNode)

  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 5.5, 32), MATERIALS.steel)
  shaft.position.set(0, 2.2, 0)
  drive.add(shaft)
  driveNode.children.push(registerPart(shaft, "Main Shaft", { material: "steel", partNumber: "RDA-3001", explode: new THREE.Vector3(0, 1.1, 0) }))

  const bigGear = makeGear(1.8, 0.5, 24, MATERIALS.brass)
  bigGear.position.set(0, 1.6, 0)
  drive.add(bigGear)
  driveNode.children.push(registerPart(bigGear, "Drive Gear", { material: "brass", partNumber: "RDA-3002", explode: new THREE.Vector3(0, -0.4, 0) }))

  const pinion = makeGear(0.9, 0.5, 14, MATERIALS.brass)
  pinion.position.set(2.5, 1.6, 0)
  drive.add(pinion)
  driveNode.children.push(registerPart(pinion, "Pinion Gear", { material: "brass", partNumber: "RDA-3003", explode: new THREE.Vector3(2, 0, 0) }))

  const pinionShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 2.4, 24), MATERIALS.steel)
  pinionShaft.position.set(2.5, 1.6, 0)
  drive.add(pinionShaft)
  driveNode.children.push(registerPart(pinionShaft, "Pinion Shaft", { material: "steel", partNumber: "RDA-3004", explode: new THREE.Vector3(2.4, 0.4, 0) }))

  const coupling = new THREE.Mesh(new THREE.CylinderGeometry(0.7, 0.7, 0.8, 32), MATERIALS.black)
  coupling.position.set(0, 4.6, 0)
  drive.add(coupling)
  driveNode.children.push(registerPart(coupling, "Coupling", { material: "black", partNumber: "RDA-3005", explode: new THREE.Vector3(0, 2.2, 0) }))

  // --- Fasteners sub-assembly ---
  const fasteners = new THREE.Group()
  fasteners.name = "Fasteners"
  root.add(fasteners)
  const fastenerNode: AssemblyNode = { id: uid("node"), name: "Fasteners", objectId: fasteners.uuid, isPart: false, children: [] }
  rootNode.children.push(fastenerNode)

  const boltGeo = new THREE.CylinderGeometry(0.18, 0.18, 1.2, 6)
  const boltHeadGeo = new THREE.CylinderGeometry(0.3, 0.3, 0.25, 6)
  const boltPositions: [number, number][] = [
    [2, 2], [-2, 2], [2, -2], [-2, -2],
  ]
  boltPositions.forEach(([x, z], i) => {
    const bolt = new THREE.Group()
    const shank = new THREE.Mesh(boltGeo, MATERIALS.black)
    const head = new THREE.Mesh(boltHeadGeo, MATERIALS.black)
    head.position.y = 0.7
    bolt.add(shank, head)
    bolt.position.set(x, 3.5, z)
    fasteners.add(bolt)
    const dir = new THREE.Vector3(x, 3, z).normalize().multiplyScalar(1.5)
    dir.y += 1.5
    fastenerNode.children.push(registerPart(bolt, `Socket Bolt M6 #${i + 1}`, { material: "black", partNumber: `RDA-40${i + 1}0`, explode: dir }))
  })

  // Center whole assembly at origin vertically
  root.position.y = -1.5

  return { root, tree: rootNode }
}
