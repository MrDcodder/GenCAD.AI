import { CadParameter, CadPart, CadUnit } from '../types/cad';

export function generateKclCode(
  projectName: string,
  unit: CadUnit,
  parameters: CadParameter[],
  parts: CadPart[]
): string {
  const safeName = projectName.replace(/[^a-zA-Z0-9 ]/g, '').trim() || 'Part';
  const lines: string[] = [
    `// ${safeName} — Parametric CAD Script`,
    `@settings(defaultLengthUnit = ${unit})`,
    '',
  ];

  for (const param of parameters) {
    const cleanName = param.name.replace(/[^a-zA-Z0-9_]/g, '_');
    lines.push(`${cleanName} = ${Number(param.value).toFixed(3)}`);
  }

  lines.push('');

  for (const part of parts) {
    const varName =
      part.name
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '_')
        .replace(/^_|_$/g, '') || 'solid';
    const d = part.dimensions;
    const pos = part.position.map((n) => Number(n.toFixed(2))).join(', ');

    if (part.type === 'box' || part.type === 'roundedBox') {
      lines.push(
        `${varName} = startSketchOn(XY)`,
        `  |> rectangle(width = ${(d.width ?? 10).toFixed(2)}, height = ${(d.depth ?? 10).toFixed(2)}, center = [0, 0])`,
        `  |> extrude(length = ${(d.height ?? 10).toFixed(2)}${part.type === 'roundedBox' ? `, fillet = ${(d.bevel ?? 0.6).toFixed(2)}` : ''})`,
        `  |> translate(xyz = [${pos}])`,
        ''
      );
    } else if (part.type === 'cylinder') {
      lines.push(
        `${varName} = startSketchOn(XY)`,
        `  |> circle(radius = ${(d.radius ?? 4).toFixed(2)})`,
        `  |> extrude(length = ${(d.height ?? 8).toFixed(2)})`,
        `  |> translate(xyz = [${pos}])`,
        ''
      );
    } else if (part.type === 'tube') {
      lines.push(
        `${varName} = startSketchOn(XY)`,
        `  |> circle(radius = ${(d.radius ?? 5).toFixed(2)})`,
        `  |> subtract2d(tool = circle(radius = ${(d.innerRadius ?? 3).toFixed(2)}))`,
        `  |> extrude(length = ${(d.height ?? 6).toFixed(2)})`,
        `  |> translate(xyz = [${pos}])`,
        ''
      );
    } else if (part.type === 'gear') {
      lines.push(
        `${varName} = involuteGear(`,
        `  outerRadius = ${(d.radius ?? 6).toFixed(2)},`,
        `  boreRadius = ${(d.innerRadius ?? 1.8).toFixed(2)},`,
        `  teeth = ${Math.round(d.teeth ?? 16)},`,
        `  thickness = ${(d.height ?? 2.2).toFixed(2)}`,
        `)`,
        ''
      );
    } else if (part.type === 'flange') {
      lines.push(
        `${varName} = mountingFlange(`,
        `  outerRadius = ${(d.radius ?? 6).toFixed(2)},`,
        `  boreRadius = ${(d.innerRadius ?? 2.4).toFixed(2)},`,
        `  boltHoles = ${Math.round(d.boltHoles ?? 6)},`,
        `  holeRadius = ${(d.holeRadius ?? 0.55).toFixed(2)},`,
        `  thickness = ${(d.height ?? 1.8).toFixed(2)}`,
        `)`,
        ''
      );
    } else if (part.type === 'bracket') {
      lines.push(
        `${varName} = lBracket(`,
        `  width = ${(d.width ?? 10).toFixed(2)},`,
        `  height = ${(d.height ?? 8).toFixed(2)},`,
        `  depth = ${(d.depth ?? 6).toFixed(2)},`,
        `  wall = ${(d.thickness ?? 1.2).toFixed(2)}`,
        `)`,
        ''
      );
    } else if (part.type === 'hex') {
      lines.push(
        `${varName} = hexPrism(`,
        `  radius = ${(d.radius ?? 4).toFixed(2)},`,
        `  boreRadius = ${(d.innerRadius ?? 1.8).toFixed(2)},`,
        `  height = ${(d.height ?? 3).toFixed(2)}`,
        `)`,
        ''
      );
    } else {
      lines.push(
        `${varName} = primitive(${part.type}, center = [${pos}])`,
        ''
      );
    }
  }

  return lines.join('\n').trim();
}

export function applyParameterEditsFromKcl(
  code: string,
  currentParams: CadParameter[]
): CadParameter[] {
  const map = new Map<string, number>();
  const regex = /^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(-?\d+(?:\.\d+)?)\s*$/gm;
  let match: RegExpExecArray | null;
  while ((match = regex.exec(code)) !== null) {
    const num = Number(match[2]);
    if (Number.isFinite(num)) {
      map.set(match[1], num);
    }
  }

  return currentParams.map((p) => {
    const cleanKey = p.name.replace(/[^a-zA-Z0-9_]/g, '_');
    const next = map.get(p.name) ?? map.get(cleanKey);
    if (next === undefined) return p;
    const clamped = Math.max(p.min, Math.min(p.max, next));
    return { ...p, value: clamped };
  });
}

export function syncPartsToPrimaryParameters(
  parts: CadPart[],
  parameters: CadParameter[]
): CadPart[] {
  if (parts.length === 0) return parts;
  const paramMap = new Map(parameters.map((p) => [p.name.toLowerCase(), p.value]));
  const length = paramMap.get('length');
  const width = paramMap.get('width');
  const height = paramMap.get('height');
  const radius = paramMap.get('outerradius') ?? paramMap.get('radius');
  const innerRadius = paramMap.get('boreradius') ?? paramMap.get('innerradius');
  const thickness = paramMap.get('thickness') ?? paramMap.get('wall');
  const teeth = paramMap.get('teeth') ?? paramMap.get('teethcount');
  const boltHoles = paramMap.get('boltholes') ?? paramMap.get('holes');

  const first = parts[0];
  const updatedFirst: CadPart = {
    ...first,
    dimensions: {
      ...first.dimensions,
      ...(length !== undefined && (first.type === 'box' || first.type === 'roundedBox' || first.type === 'bracket')
        ? { width: length }
        : {}),
      ...(width !== undefined && (first.type === 'box' || first.type === 'roundedBox' || first.type === 'bracket')
        ? { depth: width }
        : {}),
      ...(height !== undefined && first.type !== 'sphere' && first.type !== 'torus'
        ? { height }
        : {}),
      ...(radius !== undefined && (first.type === 'cylinder' || first.type === 'tube' || first.type === 'gear' || first.type === 'flange' || first.type === 'hex' || first.type === 'sphere' || first.type === 'cone' || first.type === 'torus')
        ? { radius }
        : {}),
      ...(innerRadius !== undefined && (first.type === 'tube' || first.type === 'gear' || first.type === 'flange' || first.type === 'hex')
        ? { innerRadius: Math.min(innerRadius, (radius ?? first.dimensions.radius ?? 5) * 0.85) }
        : {}),
      ...(thickness !== undefined && first.type === 'bracket'
        ? { thickness }
        : {}),
      ...(teeth !== undefined && first.type === 'gear'
        ? { teeth: Math.max(6, Math.min(48, Math.round(teeth))) }
        : {}),
      ...(boltHoles !== undefined && first.type === 'flange'
        ? { boltHoles: Math.max(3, Math.min(16, Math.round(boltHoles))) }
        : {}),
    },
  };

  if (parts.length === 1 && (first.type === 'box' || first.type === 'roundedBox' || first.type === 'cylinder' || first.type === 'tube' || first.type === 'gear' || first.type === 'flange' || first.type === 'hex' || first.type === 'bracket')) {
    const h = updatedFirst.dimensions.height ?? 10;
    updatedFirst.position = [updatedFirst.position[0], h / 2, updatedFirst.position[2]];
  }

  return [updatedFirst, ...parts.slice(1)];
}
