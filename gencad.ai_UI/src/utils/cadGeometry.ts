import * as THREE from 'three';
import { CadPart } from '../types/cad';

function createRoundedRectShape(width: number, height: number, radius: number): THREE.Shape {
  const shape = new THREE.Shape();
  const x = -width / 2;
  const y = -height / 2;
  const r = Math.min(radius, width * 0.45, height * 0.45);
  shape.moveTo(x + r, y);
  shape.lineTo(x + width - r, y);
  shape.quadraticCurveTo(x + width, y, x + width, y + r);
  shape.lineTo(x + width, y + height - r);
  shape.quadraticCurveTo(x + width, y + height, x + width - r, y + height);
  shape.lineTo(x + r, y + height);
  shape.quadraticCurveTo(x, y + height, x, y + height - r);
  shape.lineTo(x, y + r);
  shape.quadraticCurveTo(x, y, x + r, y);
  return shape;
}

function buildGearGeometry(
  outerRadius: number,
  innerRadius: number,
  height: number,
  teeth: number
): THREE.BufferGeometry {
  const toothCount = Math.max(6, Math.min(60, Math.round(teeth)));
  const rootRadius = outerRadius * 0.82;
  const pitchStep = (Math.PI * 2) / toothCount;
  const shape = new THREE.Shape();

  for (let i = 0; i < toothCount; i++) {
    const a0 = i * pitchStep;
    const a1 = a0 + pitchStep * 0.22;
    const a2 = a0 + pitchStep * 0.34;
    const a3 = a0 + pitchStep * 0.62;
    const a4 = a0 + pitchStep * 0.74;

    const p0x = Math.cos(a0) * rootRadius;
    const p0y = Math.sin(a0) * rootRadius;
    if (i === 0) shape.moveTo(p0x, p0y);
    else shape.lineTo(p0x, p0y);

    shape.lineTo(Math.cos(a1) * rootRadius, Math.sin(a1) * rootRadius);
    shape.lineTo(Math.cos(a2) * outerRadius, Math.sin(a2) * outerRadius);
    shape.lineTo(Math.cos(a3) * outerRadius, Math.sin(a3) * outerRadius);
    shape.lineTo(Math.cos(a4) * rootRadius, Math.sin(a4) * rootRadius);
  }
  shape.closePath();

  const bore = Math.max(0.1, Math.min(innerRadius, rootRadius * 0.75));
  const hole = new THREE.Path();
  hole.absarc(0, 0, bore, 0, Math.PI * 2, true);
  shape.holes.push(hole);

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: height,
    bevelEnabled: true,
    bevelThickness: Math.min(0.12, height * 0.08),
    bevelSize: Math.min(0.08, outerRadius * 0.015),
    bevelSegments: 2,
    curveSegments: 16,
  });
  geom.rotateX(-Math.PI / 2);
  geom.center();
  return geom;
}

function buildFlangeGeometry(
  outerRadius: number,
  innerRadius: number,
  height: number,
  boltHoles: number,
  holeRadius: number
): THREE.BufferGeometry {
  const shape = new THREE.Shape();
  shape.absarc(0, 0, outerRadius, 0, Math.PI * 2, false);

  const bore = Math.max(0.2, Math.min(innerRadius, outerRadius * 0.75));
  const boreHole = new THREE.Path();
  boreHole.absarc(0, 0, bore, 0, Math.PI * 2, true);
  shape.holes.push(boreHole);

  const count = Math.max(3, Math.min(20, Math.round(boltHoles)));
  const boltCircleR = bore + (outerRadius - bore) * 0.56;
  const maxHoleR = Math.min(
    holeRadius,
    (outerRadius - bore) * 0.3,
    (Math.PI * boltCircleR) / (count * 1.6)
  );
  const safeHoleR = Math.max(0.15, maxHoleR);

  for (let i = 0; i < count; i++) {
    const angle = (i / count) * Math.PI * 2;
    const cx = Math.cos(angle) * boltCircleR;
    const cy = Math.sin(angle) * boltCircleR;
    const boltPath = new THREE.Path();
    boltPath.absarc(cx, cy, safeHoleR, 0, Math.PI * 2, true);
    shape.holes.push(boltPath);
  }

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: height,
    bevelEnabled: true,
    bevelThickness: Math.min(0.14, height * 0.08),
    bevelSize: Math.min(0.12, outerRadius * 0.02),
    bevelSegments: 2,
    curveSegments: 32,
  });
  geom.rotateX(-Math.PI / 2);
  geom.center();
  return geom;
}

function buildTubeGeometry(
  outerRadius: number,
  innerRadius: number,
  height: number
): THREE.BufferGeometry {
  const shape = new THREE.Shape();
  shape.absarc(0, 0, outerRadius, 0, Math.PI * 2, false);
  const bore = Math.max(0.1, Math.min(innerRadius, outerRadius * 0.88));
  const hole = new THREE.Path();
  hole.absarc(0, 0, bore, 0, Math.PI * 2, true);
  shape.holes.push(hole);

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: height,
    bevelEnabled: true,
    bevelThickness: Math.min(0.08, height * 0.06),
    bevelSize: Math.min(0.06, outerRadius * 0.02),
    bevelSegments: 1,
    curveSegments: 36,
  });
  geom.rotateX(-Math.PI / 2);
  geom.center();
  return geom;
}

function buildBracketGeometry(
  width: number,
  height: number,
  depth: number,
  thickness: number
): THREE.BufferGeometry {
  const t = Math.max(0.3, Math.min(thickness, Math.min(width, height) * 0.4));
  const shape = new THREE.Shape();
  const hw = width / 2;
  const hh = height / 2;
  shape.moveTo(-hw, -hh);
  shape.lineTo(hw, -hh);
  shape.lineTo(hw, -hh + t);
  shape.lineTo(-hw + t, -hh + t);
  shape.lineTo(-hw + t, hh);
  shape.lineTo(-hw, hh);
  shape.closePath();

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: Math.min(0.12, t * 0.12),
    bevelSize: Math.min(0.1, t * 0.1),
    bevelSegments: 2,
    curveSegments: 12,
  });
  geom.center();
  return geom;
}

function buildHexGeometry(
  outerRadius: number,
  innerRadius: number,
  height: number
): THREE.BufferGeometry {
  const shape = new THREE.Shape();
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2;
    const x = Math.cos(a) * outerRadius;
    const y = Math.sin(a) * outerRadius;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  shape.closePath();

  if (innerRadius > 0.1) {
    const bore = Math.min(innerRadius, outerRadius * 0.72);
    const hole = new THREE.Path();
    hole.absarc(0, 0, bore, 0, Math.PI * 2, true);
    shape.holes.push(hole);
  }

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: height,
    bevelEnabled: true,
    bevelThickness: Math.min(0.15, height * 0.08),
    bevelSize: Math.min(0.1, outerRadius * 0.02),
    bevelSegments: 2,
    curveSegments: 20,
  });
  geom.rotateX(-Math.PI / 2);
  geom.center();
  return geom;
}

export function buildPartGeometry(part: CadPart): THREE.BufferGeometry {
  const d = part.dimensions;
  switch (part.type) {
    case 'box':
      return new THREE.BoxGeometry(d.width ?? 10, d.height ?? 10, d.depth ?? 10);
    case 'roundedBox': {
      const w = d.width ?? 10;
      const h = d.height ?? 4;
      const dp = d.depth ?? 10;
      const bevel = Math.min(d.bevel ?? 0.45, Math.min(w, dp, h) * 0.25);
      const shape = createRoundedRectShape(
        Math.max(0.4, w - bevel * 2),
        Math.max(0.4, dp - bevel * 2),
        Math.max(0.2, bevel * 1.4)
      );
      const geom = new THREE.ExtrudeGeometry(shape, {
        depth: Math.max(0.2, h - bevel * 2),
        bevelEnabled: true,
        bevelThickness: bevel,
        bevelSize: bevel,
        bevelSegments: 3,
      });
      geom.rotateX(-Math.PI / 2);
      geom.center();
      return geom;
    }
    case 'cylinder':
      return new THREE.CylinderGeometry(d.radius ?? 4, d.radius ?? 4, d.height ?? 8, 36);
    case 'tube':
      return buildTubeGeometry(d.radius ?? 5, d.innerRadius ?? 3, d.height ?? 6);
    case 'sphere':
      return new THREE.SphereGeometry(d.radius ?? 5, 36, 24);
    case 'cone':
      return new THREE.CylinderGeometry(d.radiusTop ?? 0, d.radius ?? 4, d.height ?? 8, 36);
    case 'torus':
      return new THREE.TorusGeometry(d.radius ?? 5, d.tubeRadius ?? 1.2, 20, 48);
    case 'gear':
      return buildGearGeometry(d.radius ?? 6, d.innerRadius ?? 1.8, d.height ?? 2.2, d.teeth ?? 16);
    case 'flange':
      return buildFlangeGeometry(
        d.radius ?? 7,
        d.innerRadius ?? 2.8,
        d.height ?? 2,
        d.boltHoles ?? 6,
        d.holeRadius ?? 0.6
      );
    case 'bracket':
      return buildBracketGeometry(d.width ?? 10, d.height ?? 8, d.depth ?? 6, d.thickness ?? 1.2);
    case 'hex':
      return buildHexGeometry(d.radius ?? 5, d.innerRadius ?? 2.2, d.height ?? 3.5);
    default:
      return new THREE.BoxGeometry(10, 10, 10);
  }
}
