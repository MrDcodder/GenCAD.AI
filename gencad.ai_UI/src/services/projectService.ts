import { supabase } from '../supabase';
import { AssistantMode, CadProjectData, ChatMessageData } from '../types/cad';
import {
  buildFeaturesFromParts,
  LIMITS,
  sanitizeId,
  sanitizeParameters,
  sanitizeParts,
  sanitizeUnit,
} from '../utils/validation';

function sanitizeProjectForWrite(project: CadProjectData, ownerId: string) {
  const safeId = sanitizeId(project.id, 'proj');
  const safeUnit = sanitizeUnit(project.unit);
  const safeParams = sanitizeParameters(project.parameters, safeUnit);
  const safeParts = sanitizeParts(project.parts);
  const safeFeatures = (project.features?.length ? project.features : buildFeaturesFromParts(safeParts))
    .slice(0, LIMITS.MAX_FEATURES)
    .map((f, i) => ({
      id: sanitizeId(f.id || `feat_${i}`, 'feat'),
      name: String(f.name || 'feature').slice(0, 48),
      kind: f.kind || 'solid',
      ...(f.axisLabel ? { axisLabel: f.axisLabel } : {}),
      visible: Boolean(f.visible),
      ...(f.partId ? { partId: sanitizeId(f.partId, 'part') } : {}),
    }));

  return {
    id: safeId,
    ownerId,
    name: String(project.name || 'Untitled').trim().slice(0, LIMITS.MAX_PROJECT_NAME) || 'Untitled',
    activeFileName:
      String(project.activeFileName || 'main.kcl')
        .replace(/[^a-zA-Z0-9_.-]/g, '')
        .slice(0, LIMITS.MAX_FILENAME_LEN) || 'main.kcl',
    unit: safeUnit,
    kclCode: String(project.kclCode || '').slice(0, LIMITS.MAX_KCL_LEN),
    freecadMacroCode: String(project.freecadMacroCode || '').slice(0, LIMITS.MAX_KCL_LEN),
    parameters: safeParams.map((p) => ({
      name: p.name,
      value: p.value,
      unit: p.unit,
      min: p.min,
      max: p.max,
      step: p.step,
    })),
    features: safeFeatures,
    parts: safeParts.map((p) => ({
      id: p.id,
      name: p.name,
      type: p.type,
      position: p.position,
      rotation: p.rotation,
      dimensions: Object.fromEntries(
        Object.entries(p.dimensions).filter(([, v]) => v !== undefined && Number.isFinite(v))
      ),
      color: p.color,
      metalness: p.metalness ?? 0.12,
      roughness: p.roughness ?? 0.65,
      visible: p.visible !== false,
    })),
  };
}

export async function listUserProjects(ownerId: string): Promise<CadProjectData[]> {
  const path = 'projects';
  const { data, error } = await supabase
    .from('projects')
    .select('*')
    .eq('owner_id', ownerId)
    .order('updated_at', { ascending: false })
    .limit(50);
  if (error) throw new Error(`Failed to list projects: ${error.message}`);

  return (data || []).map((row) => {
    const unit = sanitizeUnit(row.unit);
    const parts = sanitizeParts(row.parts);
    return {
      id: row.id,
      ownerId: String(row.owner_id || ownerId),
      name: String(row.name || 'Untitled'),
      activeFileName: String(row.active_file_name || 'main.kcl'),
      unit,
      kclCode: String(row.kcl_code || ''),
      freecadMacroCode: String(row.freecad_macro_code || ''),
      parameters: sanitizeParameters(row.parameters, unit),
      features: Array.isArray(row.features) ? row.features : buildFeaturesFromParts(parts),
      parts,
      createdAt: row.created_at ?? null,
      updatedAt: row.updated_at ?? null,
    };
  });
}

export async function createCloudProject(project: CadProjectData, ownerId: string): Promise<void> {
  const payload = sanitizeProjectForWrite(project, ownerId);
  const path = `projects/${payload.id}`;
  const now = new Date().toISOString();
  const { error } = await supabase.from('projects').upsert({
    id: payload.id,
    owner_id: ownerId,
    name: payload.name,
    active_file_name: payload.activeFileName,
    unit: payload.unit,
    kcl_code: payload.kclCode,
    freecad_macro_code: payload.freecadMacroCode,
    parameters: payload.parameters,
    features: payload.features,
    parts: payload.parts,
    created_at: now,
    updated_at: now,
  });
  if (error) throw new Error(`Failed to create project ${path}: ${error.message}`);
}

export async function updateCloudProject(project: CadProjectData, ownerId: string): Promise<void> {
  const payload = sanitizeProjectForWrite(project, ownerId);
  const path = `projects/${payload.id}`;
  const { error } = await supabase
    .from('projects')
    .update({
      name: payload.name,
      active_file_name: payload.activeFileName,
      unit: payload.unit,
      kcl_code: payload.kclCode,
      freecad_macro_code: payload.freecadMacroCode,
      parameters: payload.parameters,
      features: payload.features,
      parts: payload.parts,
      updated_at: new Date().toISOString(),
    })
    .eq('id', payload.id)
    .eq('owner_id', ownerId);
  if (error) throw new Error(`Failed to update project ${path}: ${error.message}`);
}

export async function deleteCloudProject(projectId: string): Promise<void> {
  const safeId = sanitizeId(projectId, 'proj');
  const path = `projects/${safeId}`;
  const { error } = await supabase.from('projects').delete().eq('id', safeId);
  if (error) throw new Error(`Failed to delete project ${path}: ${error.message}`);
}

export async function listProjectMessages(
  projectId: string,
  ownerId: string
): Promise<ChatMessageData[]> {
  const safeProjId = sanitizeId(projectId, 'proj');
  const path = `projects/${safeProjId}/messages`;
  const { data, error } = await supabase
    .from('project_messages')
    .select('*')
    .eq('project_id', safeProjId)
    .eq('owner_id', ownerId)
    .order('created_at', { ascending: true })
    .limit(50);
  if (error) throw new Error(`Failed to list messages ${path}: ${error.message}`);

  return (data || []).map((row) => ({
    id: row.id,
    ownerId: String(row.owner_id || ownerId),
    role: (row.role === 'assistant' ? 'assistant' : 'user') as 'user' | 'assistant',
    text: String(row.text || ''),
    mode: (row.mode === 'Precise' || row.mode === 'Concept' ? row.mode : 'Auto') as AssistantMode,
    summary: String(row.summary || ''),
    createdAt: row.created_at ?? null,
  }));
}

export async function saveProjectMessage(
  projectId: string,
  msg: ChatMessageData,
  ownerId: string
): Promise<void> {
  const safeProjId = sanitizeId(projectId, 'proj');
  const safeMsgId = sanitizeId(msg.id, 'msg');
  const path = `projects/${safeProjId}/messages/${safeMsgId}`;
  const { error } = await supabase.from('project_messages').upsert({
    id: safeMsgId,
    project_id: safeProjId,
    owner_id: ownerId,
    role: msg.role === 'assistant' ? 'assistant' : 'user',
    text: String(msg.text || ' ').slice(0, LIMITS.MAX_MSG_TEXT),
    mode: msg.mode === 'Precise' || msg.mode === 'Concept' ? msg.mode : 'Auto',
    summary: String(msg.summary || '').slice(0, LIMITS.MAX_MSG_SUMMARY),
    created_at: new Date().toISOString(),
  });
  if (error) throw new Error(`Failed to save message ${path}: ${error.message}`);
}
