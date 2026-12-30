import dotenv from 'dotenv';
import express from 'express';
import path from 'path';
import { fileURLToPath } from 'url';
import { spawn, ChildProcess } from 'child_process';

dotenv.config();

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
app.use(express.json({ limit: '2mb' }));

const PORT = Number(process.env.PORT) || 3000;

const QWEN_URL = process.env.QWEN_URL || 'http://127.0.0.1:8080';
let qwenProcess: ChildProcess | null = null;

const CAD_RESPONSE_SCHEMA = {
  type: 'object',
  properties: {
    projectName: { type: 'string', description: 'Short 1-3 word CAD part name, e.g. Flange, Spur Gear, Enclosure' },
    reply: { type: 'string', description: 'Concise 1-2 sentence engineering summary of what was modeled or changed.' },
    changeSummary: { type: 'string', description: 'Short change label under 80 characters.' },
    parameters: {
      type: 'array',
      description: 'Up to 12 key editable numeric dimensions controlling the part.',
      items: {
        type: 'object',
        properties: {
          name: { type: 'string' },
          value: { type: 'number' },
          unit: { type: 'string' },
          min: { type: 'number' },
          max: { type: 'number' },
          step: { type: 'number' },
        },
        required: ['name', 'value', 'unit', 'min', 'max', 'step'],
      },
    },
    parts: {
      type: 'array',
      description: '1 to 20 3D CAD solid parts composing the assembly in right-handed Y-up coordinates (mm scale roughly 1-30 units).',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          name: { type: 'string' },
          type: {
            type: 'string',
            enum: ['box', 'roundedBox', 'cylinder', 'tube', 'sphere', 'cone', 'torus', 'gear', 'flange', 'bracket', 'hex'],
          },
          position: {
            type: 'array',
            items: { type: 'number' },
            description: '[x, y, z] center coordinates in world units.',
          },
          rotation: {
            type: 'array',
            items: { type: 'number' },
            description: '[rx, ry, rz] Euler angles in degrees.',
          },
          dimensions: {
            type: 'object',
            properties: {
              width: { type: 'number' },
              height: { type: 'number' },
              depth: { type: 'number' },
              radius: { type: 'number' },
              innerRadius: { type: 'number' },
              radiusTop: { type: 'number' },
              tubeRadius: { type: 'number' },
              bevel: { type: 'number' },
              teeth: { type: 'number' },
              boltHoles: { type: 'number' },
              holeRadius: { type: 'number' },
              thickness: { type: 'number' },
            },
          },
          color: { type: 'string', description: 'Hex color e.g. #b8bcc4, #8c929c, #5e646e, #d4d7dc' },
          metalness: { type: 'number' },
          roughness: { type: 'number' },
        },
        required: ['id', 'name', 'type', 'position', 'rotation', 'dimensions', 'color'],
      },
    },
    kclCode: {
      type: 'string',
      description: 'Clean readable KCL-style parametric CAD code matching the generated parameters and parts.',
    },
    freecadMacroCode: {
      type: 'string',
      description: 'Executable FreeCAD Python macro using Part and FreeCAD APIs. Every variable must be defined in the macro.',
    },
  },
  required: ['projectName', 'reply', 'changeSummary', 'parameters', 'parts', 'kclCode', 'freecadMacroCode'],
};

const SYSTEM_INSTRUCTION = `You are GenCAD AI, an expert parametric mechanical CAD engineer.
Convert the user's natural-language design request (and optional current model JSON) into a clean, physically accurate 3D parametric CAD assembly.

Coordinate & scale conventions:
- Right-handed Y-up coordinate system.
- Ground plane sits at Y = 0; place objects centered at Y = height/2 or stacked cleanly so parts sit flush together with zero floating gaps unless intentionally suspended.
- Keep overall assembly bounding box roughly between 4 and 24 units wide for ideal viewport framing.
- Use neutral machined industrial colors unless the user specifies a color: light CAD gray (#c2c5cb), satin aluminum (#b8bec7), dark anodized (#4d525b), steel (#9ba2ad), brass (#c8a96e), copper (#b87854), titanium (#8b909a).
- For complex objects (enclosures, robots, actuators, valve housings, planetary gears, drone frames, motor mounts, heat sinks, wheels, wrenches, chess pieces, etc.), compose 3 to 16 distinct parts cleanly using the supported primitives:
  - box: dimensions { width, height, depth }
  - roundedBox: dimensions { width, height, depth, bevel }
  - cylinder: dimensions { radius, height }
  - tube: dimensions { radius, innerRadius, height } (hollow cylinder / ring / bushing)
  - sphere: dimensions { radius }
  - cone: dimensions { radius, radiusTop, height } (frustum/cone/nozzle)
  - torus: dimensions { radius, tubeRadius } (o-ring, wheel tire, handle)
  - gear: dimensions { radius, innerRadius, height, teeth } (true extruded toothed spur gear)
  - flange: dimensions { radius, innerRadius, height, boltHoles, holeRadius } (extruded disc with center bore & bolt hole circle)
  - bracket: dimensions { width, height, depth, thickness, holeRadius } (extruded L-bracket with mounting holes)
  - hex: dimensions { radius, innerRadius, height } (hex nut or hex bolt head)
- For gears, flanges, and flat rings oriented vertically vs horizontally: cylinder/tube/gear/flange/hex default to axis along Y (flat on ground plane). Rotate rx=90 to stand upright facing Z.
- When modifying an existing model, preserve unchanged parts and apply the user's requested edits faithfully.
- Parameter names should be concise camelCase or snake_case (e.g. length, width, height, outerRadius, thickness, teethCount).
- Provide clean, readable KCL-like code in kclCode defining those parameters and features.
- Keep reply brief (1-2 crisp engineering sentences).`;

async function probeQwen(): Promise<boolean> {
  try {
    const response = await fetch(`${QWEN_URL}/health`, { signal: AbortSignal.timeout(1500) });
    return response.ok;
  } catch {
    return false;
  }
}

async function ensureQwenRunning(): Promise<void> {
  if (await probeQwen()) return;

  const projectRoot = path.resolve(__dirname, '..');
  const llamaDir = path.join(projectRoot, 'llama-b13683-bin-win-cuda-12.4-x64');
  const modelPath = path.join(projectRoot, 'Chat Model', 'models', 'qwen2.5-coder-7b-instruct-q4_k_m.gguf');
  const serverPath = path.join(llamaDir, 'llama-server.exe');

  qwenProcess = spawn(serverPath, [
    '-m', modelPath,
    '--host', '127.0.0.1',
    '--port', '8080',
    '--ctx-size', '4096',
    '--n-gpu-layers', '999',
    '--threads', '6',
  ], {
    cwd: llamaDir,
    stdio: 'ignore',
  });

  qwenProcess.on('exit', (code) => {
    qwenProcess = null;
    if (code !== null && code !== 0) console.error(`Qwen llama-server exited with code ${code}`);
  });

  for (let attempt = 0; attempt < 60; attempt++) {
    await new Promise((resolve) => setTimeout(resolve, 500));
    if (await probeQwen()) return;
  }
  throw new Error('Qwen could not start on the local CUDA llama.cpp server.');
}

function extractJsonObject(text: string): Record<string, unknown> {
  const start = text.indexOf('{');
  const end = text.lastIndexOf('}');
  if (start < 0 || end <= start) throw new Error('Qwen returned no JSON object.');
  return JSON.parse(text.slice(start, end + 1));
}

app.get('/api/health', async (_req, res) => {
  const qwenReady = await probeQwen();
  res.json({ ok: qwenReady, qwenReady, qwenUrl: QWEN_URL });
});

app.post('/api/cad/generate', async (req, res) => {
  try {
    const { prompt, mode, currentProject } = req.body ?? {};

    if (typeof prompt !== 'string' || !prompt.trim()) {
      res.status(400).json({ error: 'Please enter a design description.' });
      return;
    }

    if (prompt.length > 2000) {
      res.status(400).json({ error: 'Design prompt must be under 2,000 characters.' });
      return;
    }

    await ensureQwenRunning();

    const modeHint =
      mode === 'Precise'
        ? 'Focus on tight parametric engineering dimensions, realistic bolt circles, and accurate mechanical proportions.'
        : mode === 'Concept'
          ? 'Explore a bold, multi-part industrial design silhouette with clean secondary details.'
          : 'Balance clean parametric accuracy with a rich multi-part silhouette.';

    const currentContext = currentProject
      ? `\n\nCurrent workspace model to modify or extend:\n${JSON.stringify({
          name: currentProject.name,
          unit: currentProject.unit,
          parameters: Array.isArray(currentProject.parameters) ? currentProject.parameters.slice(0, 16) : [],
          parts: Array.isArray(currentProject.parts) ? currentProject.parts.slice(0, 24) : [],
        })}`
      : '';

    const fullPrompt = `${SYSTEM_INSTRUCTION}\n\nMode: ${mode || 'Auto'} — ${modeHint}\nUser request: ${prompt.trim()}${currentContext}\n\nThe following JSON schema describes the required response structure. DO NOT return the schema itself, keys named "properties", "required", or "type". Return a fully filled instance with real dimensions and real parts:\n${JSON.stringify(CAD_RESPONSE_SCHEMA)}\nConcrete example only: {"projectName":"Mounting Plate","reply":"Created a parametric mounting plate.","changeSummary":"Plate updated","parameters":[{"name":"length","value":100,"unit":"mm","min":20,"max":300,"step":1},{"name":"width","value":80,"unit":"mm","min":20,"max":300,"step":1},{"name":"thickness","value":10,"unit":"mm","min":1,"max":50,"step":0.5}],"parts":[{"id":"plate_1","name":"Mounting Plate","type":"box","position":[0,5,0],"rotation":[0,0,0],"dimensions":{"width":100,"height":10,"depth":80},"color":"#c4c7ce","metalness":0.12,"roughness":0.65}],"kclCode":"length = 100","freecadMacroCode":"import FreeCAD, Part\\nplate = Part.makeBox(100, 10, 80)\\nobj = FreeCAD.ActiveDocument.addObject('Part::Feature','Plate')\\nobj.Shape = plate"}\nFreecadMacroCode requirements: use valid FreeCAD Python with explicit imports, define all variables, define hole positions explicitly, use Part.makeBox, Part.makeCylinder, and documented cut operations. Do not use undefined variables, os.system, subprocess, eval, exec, or open(). Do not use markdown fences or comments outside the JSON.`;

    const response = await fetch(`${QWEN_URL}/v1/chat/completions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: [{ role: 'user', content: fullPrompt }],
        temperature: mode === 'Concept' ? 0.45 : 0.1,
        top_p: 0.95,
        max_tokens: 3500,
        stream: false,
      }),
      signal: AbortSignal.timeout(300000),
    });

    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`Qwen request failed (${response.status}): ${detail}`);
    }

    const completion = await response.json() as {
      choices?: Array<{ message?: { content?: string } }>;
    };
    const rawText = completion.choices?.[0]?.message?.content?.trim();
    if (!rawText) throw new Error('Qwen returned an empty response.');

    let parsed: Record<string, unknown>;
    try {
      parsed = extractJsonObject(rawText);
    } catch {
      res.status(502).json({ error: 'Could not parse Qwen-generated CAD JSON. Please refine your prompt.' });
      return;
    }

    const macroCode = typeof parsed.freecadMacroCode === 'string' ? parsed.freecadMacroCode : '';
    if (/\b(?:os\.system|subprocess|eval|exec|open\s*\(|__import__|execfile)\b/i.test(macroCode)) {
      res.status(422).json({ error: 'Qwen generated an unsafe FreeCAD macro. Generation was blocked.' });
      return;
    }

    res.json({ result: parsed, provider: 'qwen2.5-coder-7b-instruct-q4_k_m', accelerator: 'cuda' });
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : 'Unexpected local modeling error.';
    console.error('Qwen CAD generation error:', message);
    res.status(503).json({ error: `Qwen local model is unavailable: ${message}` });
  }
});

async function startServer() {
  const isProd = process.env.NODE_ENV === 'production';
  if (!isProd) {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.resolve(__dirname, 'dist');
    app.use(express.static(distPath));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distPath, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`GenCAD.AI server listening on http://localhost:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
