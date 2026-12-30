import { CadFeature, CadParameter, CadPart, CadPrimitiveType, CadUnit } from '../types/cad';

export const ID_PATTERN = /^[a-zA-Z0-9_-]+$/;
export const FILENAME_PATTERN = /^[a-zA-Z0-9_.-]+$/;

export const LIMITS = {
  MAX_ID_LEN: 128,
  MAX_PROJECT_NAME: 80,
  MAX_FILENAME_LEN: 64,
  MAX_KCL_LEN: 20000,
  MAX_DISPLAY_NAME: 120,
  MAX_EMAIL_LEN: 200,
  MAX_PHOTO_URL: 512,
  MAX_PARAMS: 24,
  MAX_FEATURES: 40,
  MAX_PARTS: 32,
  MAX_MSG_TEXT: 4000,
  MAX_MSG_SUMMARY: 240,
};

const VALID_TYPES = new Set<CadPrimitiveType>([
  'box',
  'roundedBox',
  'cylinder',
  'tube',
  'sphere',
  'cone',
  'torus',
  'gear',
  'flange',
  'bracket',
  'hex',
]);

const VALID_UNITS = new Set<CadUnit>(['mm', 'cm', 'in']);

export function sanitizeId(raw: string, fallbackPrefix = 'item'): string {
  const cleaned = String(raw || '').replace(/[^a-zA-Z0-9_-]/g, '').slice(0, LIMITS.MAX_ID_LEN);
  return cleaned || `${fallbackPrefix}_${Date.now()}`;
}

export function sanitizeUnit(raw: unknown): CadUnit {
  return typeof raw === 'string' && VALID_UNITS.has(raw as CadUnit) ? (raw as CadUnit) : 'mm';
}

export function clampNum(val: unknown, min: number, max: number, fallback: number): number {
  const n = Number(val);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(min, Math.min(max, n));
}

export function sanitizeParameters(raw: unknown, fallbackUnit: CadUnit = 'mm'): CadParameter[] {
  if (!Array.isArray(raw)) return [];
  return raw.slice(0, LIMITS.MAX_PARAMS).map((item, idx) => {
    const obj = (item && typeof item === 'object' ? item : {}) as Record<string, unknown>;
    const name = String(obj.name ?? `param_${idx + 1}`).replace(/[^a-zA-Z0-9_]/g, '').slice(0, 32) || `param_${idx + 1}`;
    const min = clampNum(obj.min, 0.05, 500, 0.5);
    const max = clampNum(obj.max, min + 1, 1000, 40);
    const value = clampNum(obj.value, min, max, (min + max) / 4);
    const step = clampNum(obj.step, 0.05, 10, 0.5);
    return {
      name,
      value: Number(value.toFixed(3)),
      unit: sanitizeUnit(obj.unit ?? fallbackUnit),
      min,
      max,
      step,
    };
  });
}

export function sanitizeParts(raw: unknown): CadPart[] {
  if (!Array.isArray(raw)) return [];
  return raw.slice(0, LIMITS.MAX_PARTS).map((item, idx) => {
    const obj = (item && typeof item === 'object' ? item : {}) as Record<string, unknown>;
    const rawType = typeof obj.type === 'string' ? obj.type : 'box';
    const type: CadPrimitiveType = VALID_TYPES.has(rawType as CadPrimitiveType) ? (rawType as CadPrimitiveType) : 'box';
    const posArr = Array.isArray(obj.position) ? obj.position : [0, 0, 0];
    const rotArr = Array.isArray(obj.rotation) ? obj.rotation : [0, 0, 0];
    const d = (obj.dimensions && typeof obj.dimensions === 'object' ? obj.dimensions : {}) as Record<string, unknown>;
    const rawColor = typeof obj.color === 'string' && /^#[0-9a-fA-F]{6}$/.test(obj.color) ? obj.color : '#c4c7ce';

    return {
      id: sanitizeId(String(obj.id ?? `part_${idx + 1}`), 'part'),
      name: String(obj.name ?? `${type}_${idx + 1}`).trim().slice(0, 48) || `part_${idx + 1}`,
      type,
      position: [
        clampNum(posArr[0], -100, 100, 0),
        clampNum(posArr[1], -100, 100, 0),
        clampNum(posArr[2], -100, 100, 0),
      ],
      rotation: [
        clampNum(rotArr[0], -360, 360, 0),
        clampNum(rotArr[1], -360, 360, 0),
        clampNum(rotArr[2], -360, 360, 0),
      ],
      dimensions: {
        width: d.width !== undefined ? clampNum(d.width, 0.2, 80, 10) : undefined,
        height: d.height !== undefined ? clampNum(d.height, 0.2, 80, 10) : undefined,
        depth: d.depth !== undefined ? clampNum(d.depth, 0.2, 80, 10) : undefined,
        radius: d.radius !== undefined ? clampNum(d.radius, 0.15, 50, 5) : undefined,
        innerRadius: d.innerRadius !== undefined ? clampNum(d.innerRadius, 0.05, 45, 2) : undefined,
        radiusTop: d.radiusTop !== undefined ? clampNum(d.radiusTop, 0, 50, 0) : undefined,
        tubeRadius: d.tubeRadius !== undefined ? clampNum(d.tubeRadius, 0.05, 20, 1) : undefined,
        bevel: d.bevel !== undefined ? clampNum(d.bevel, 0, 5, 0.4) : undefined,
        teeth: d.teeth !== undefined ? Math.round(clampNum(d.teeth, 6, 60, 16)) : undefined,
        boltHoles: d.boltHoles !== undefined ? Math.round(clampNum(d.boltHoles, 3, 24, 6)) : undefined,
        holeRadius: d.holeRadius !== undefined ? clampNum(d.holeRadius, 0.1, 10, 0.5) : undefined,
        thickness: d.thickness !== undefined ? clampNum(d.thickness, 0.2, 20, 1.2) : undefined,
      },
      color: rawColor,
      metalness: obj.metalness !== undefined ? clampNum(obj.metalness, 0, 1, 0.12) : 0.12,
      roughness: obj.roughness !== undefined ? clampNum(obj.roughness, 0.05, 1, 0.65) : 0.65,
      visible: obj.visible !== false,
    };
  });
}

export function buildFeaturesFromParts(parts: CadPart[]): CadFeature[] {
  const base: CadFeature[] = [
    { id: 'plane_xz', name: 'Front plane', kind: 'plane', axisLabel: 'XZ', visible: false },
    { id: 'plane_xy', name: 'Top plane', kind: 'plane', axisLabel: 'XY', visible: false },
    { id: 'plane_yz', name: 'Side plane', kind: 'plane', axisLabel: 'YZ', visible: false },
    { id: 'sketch_profile', name: 'profile', kind: 'sketch', visible: true },
    { id: 'region_footprint', name: 'footprintRegion', kind: 'region', visible: true },
  ];

  const solidFeatures: CadFeature[] = parts.slice(0, LIMITS.MAX_FEATURES - base.length).map((p) => ({
    id: `feat_${p.id}`,
    name: p.name,
    kind: 'solid',
    visible: p.visible !== false,
    partId: p.id,
  }));

  return [...base, ...solidFeatures];
}
