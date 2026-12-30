import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Box,
  Camera,
  Check,
  ChevronDown,
  ChevronRight,
  Circle,
  Code2,
  Cog,
  Command,
  Compass,
  Copy,
  Download,
  Eye,
  EyeOff,
  FileCode2,
  FolderOpen,
  Grid3X3,
  Hexagon,
  Layers,
  LayoutGrid,
  Loader2,
  Lock,
  LogOut,
  MessageSquare,
  Minus,
  Paperclip,
  PenTool,
  Plus,
  Redo2,
  RotateCcw,
  Ruler,
  Save,
  Sparkles,
  Square,
  Trash2,
  Undo2,
  Upload,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import {
  createCloudProject,
  deleteCloudProject,
  listProjectMessages,
  listUserProjects,
  saveProjectMessage,
  updateCloudProject,
} from '../services/projectService';
import {
  AssistantMode,
  CadPart,
  CadPrimitiveType,
  CadProjectData,
  CadUnit,
  ChatMessageData,
  LibraryPreset,
  NamedView,
  PlaneVisibility,
  ShadingMode,
} from '../types/cad';
import { downloadTextFile } from '../utils/exportCad';
import {
  applyParameterEditsFromKcl,
  generateKclCode,
  syncPartsToPrimaryParameters,
} from '../utils/kclGenerator';
import { createDefaultBoxProject, LIBRARY_PRESETS } from '../utils/presets';
import { buildFeaturesFromParts, sanitizeId, sanitizeParameters, sanitizeParts } from '../utils/validation';
import { CadViewport, CadViewportHandle } from './CadViewport';
import { CommandPalette } from './CommandPalette';
import { LibrariesModal } from './LibrariesModal';

interface CadWorkspaceProps {
  onBackToWebsite: () => void;
}

const ASSISTANT_PROMPTS = [
  'Machined mounting flange with 6 bolt holes',
  '18-tooth spur gear with central shaft hub',
  'Finned aluminum electronics enclosure',
  'Reinforced L-bracket with mounting plate',
];

function unitFactor(unit: CadUnit): number {
  if (unit === 'cm') return 0.1;
  if (unit === 'in') return 0.03937;
  return 1;
}

export function CadWorkspace({ onBackToWebsite }: CadWorkspaceProps) {
  const { user, signOutUser } = useAuth();
  const uid = user?.uid ?? '';
  const viewportRef = useRef<CadViewportHandle | null>(null);

  // Project list & open tabs
  const [projects, setProjects] = useState<CadProjectData[]>([]);
  const [openTabIds, setOpenTabIds] = useState<string[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string>('');
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [saveState, setSaveState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');
  const [toast, setToast] = useState<string | null>(null);

  // Undo / redo history per session
  const [undoStack, setUndoStack] = useState<CadProjectData[]>([]);
  const [redoStack, setRedoStack] = useState<CadProjectData[]>([]);

  // Viewport & UI states
  const [planes, setPlanes] = useState<PlaneVisibility>({ xz: false, xy: false, yz: false });
  const [showGrid, setShowGrid] = useState(false);
  const [shadingMode, setShadingMode] = useState<ShadingMode>('cad');
  const [isOrthographic, setIsOrthographic] = useState(false);
  const [selectedPartId, setSelectedPartId] = useState<string | null>(null);
  const [selectionLabel, setSelectionLabel] = useState('No selection');
  const [lastBuildTime, setLastBuildTime] = useState('0.2 s');

  // Left sidebar accordions
  const [featureTreeOpen, setFeatureTreeOpen] = useState(true);
  const [namedViewsOpen, setNamedViewsOpen] = useState(false);
  const [textEditorOpen, setTextEditorOpen] = useState(false);
  const [projectFilesOpen, setProjectFilesOpen] = useState(true);
  const [leftRailTab, setLeftRailTab] = useState<'tree' | 'code' | 'files'>('tree');
  const [codeDraft, setCodeDraft] = useState('');
  const [freecadMacroDraft, setFreecadMacroDraft] = useState('');
  const [editingParamName, setEditingParamName] = useState<string | null>(null);

  // Menus & Modals
  const [commandsOpen, setCommandsOpen] = useState(false);
  const [librariesOpen, setLibrariesOpen] = useState(false);
  const [arrangeMenuOpen, setArrangeMenuOpen] = useState(false);
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [activityMenuOpen, setActivityMenuOpen] = useState(false);
  const [modeMenuOpen, setModeMenuOpen] = useState(false);
  const [unitMenuOpen, setUnitMenuOpen] = useState(false);
  const [promoDismissed, setPromoDismissed] = useState(false);
  const [sessionMinutes, setSessionMinutes] = useState(0);

  // Chat / AI Assistant
  const [messages, setMessages] = useState<ChatMessageData[]>([]);
  const [promptInput, setPromptInput] = useState('');
  const [assistantMode, setAssistantMode] = useState<AssistantMode>('Auto');
  const [generating, setGenerating] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [emblemFailed, setEmblemFailed] = useState(false);
  const chatScrollRef = useRef<HTMLDivElement | null>(null);
  const saveTimerRef = useRef<number | null>(null);
  const latestProjectRef = useRef<CadProjectData | null>(null);
  const [persistedIds, setPersistedIds] = useState<string[]>([]);
  const persistedIdsRef = useRef<Set<string>>(new Set());

  const markProjectPersisted = useCallback((projectId: string) => {
    persistedIdsRef.current.add(projectId);
    setPersistedIds((prev) => (prev.includes(projectId) ? prev : [...prev, projectId]));
  }, []);

  const activeProject = useMemo(
    () => projects.find((p) => p.id === activeProjectId) ?? projects[0] ?? null,
    [projects, activeProjectId]
  );
  latestProjectRef.current = activeProject;

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((prev) => (prev === msg ? null : prev));
    }, 2600);
  }, []);

  // Track real session minutes
  useEffect(() => {
    const start = Date.now();
    const timer = window.setInterval(() => {
      setSessionMinutes(Math.floor((Date.now() - start) / 60000));
    }, 30000);
    return () => window.clearInterval(timer);
  }, []);

  // Ctrl+K shortcut
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCommandsOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // Load user's cloud CAD projects on mount
  useEffect(() => {
    if (!uid) return;
    let cancelled = false;
    persistedIdsRef.current = new Set();
    setPersistedIds([]);

    (async () => {
      setLoadingProjects(true);
      try {
        const list = await listUserProjects(uid);
        if (cancelled) return;
        if (list.length > 0) {
          list.forEach((p) => persistedIdsRef.current.add(p.id));
          setPersistedIds(list.map((p) => p.id));
          setProjects(list);
          setOpenTabIds([list[0].id]);
          setActiveProjectId(list[0].id);
          setCodeDraft(list[0].kclCode);
        } else {
          const defaultBox = createDefaultBoxProject(uid, `proj_${uid.slice(0, 8)}_box`);
          setProjects([defaultBox]);
          setOpenTabIds([defaultBox.id]);
          setActiveProjectId(defaultBox.id);
          setCodeDraft(defaultBox.kclCode);
          try {
            await createCloudProject(defaultBox, uid);
            if (!cancelled) {
              markProjectPersisted(defaultBox.id);
              setSaveState('saved');
            }
          } catch {
            if (!cancelled) setSaveState('error');
          }
        }
      } catch (err) {
        console.error('Failed to load projects:', err);
        if (!cancelled) {
          const fallbackBox = createDefaultBoxProject(uid, `proj_${uid.slice(0, 8)}_box`);
          setProjects([fallbackBox]);
          setOpenTabIds([fallbackBox.id]);
          setActiveProjectId(fallbackBox.id);
          setCodeDraft(fallbackBox.kclCode);
          setSaveState('error');
        }
      } finally {
        if (!cancelled) setLoadingProjects(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [uid, markProjectPersisted]);

  // Load chat messages only after the parent project record exists in Supabase
  useEffect(() => {
    if (!uid || !activeProjectId || !persistedIds.includes(activeProjectId)) {
      setMessages([]);
      return;
    }
    let cancelled = false;
    setChatError(null);
    listProjectMessages(activeProjectId, uid)
      .then((list) => {
        if (!cancelled) setMessages(list);
      })
      .catch(() => {
        if (!cancelled) setMessages([]);
      });
    return () => {
      cancelled = true;
    };
  }, [uid, activeProjectId, persistedIds]);

  useEffect(() => {
    if (activeProject) {
      setCodeDraft(activeProject.kclCode);
    }
  }, [activeProject?.id, activeProject?.kclCode]);

  useEffect(() => {
    if (chatScrollRef.current) {
      chatScrollRef.current.scrollTop = chatScrollRef.current.scrollHeight;
    }
  }, [messages, generating]);

  // Debounced cloud persistence (>= 1.2s, never on keystrokes/drags)
  const scheduleCloudSave = useCallback(
    (updated: CadProjectData) => {
      if (!uid) return;
      if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current);
      setSaveState('saving');
      saveTimerRef.current = window.setTimeout(async () => {
        try {
          if (persistedIdsRef.current.has(updated.id)) {
            await updateCloudProject(updated, uid);
          } else {
            await createCloudProject(updated, uid);
            markProjectPersisted(updated.id);
          }
          setSaveState('saved');
        } catch {
          setSaveState('error');
        }
      }, 1200);
    },
    [uid, markProjectPersisted]
  );

  const commitProjectChange = useCallback(
    (updater: (prev: CadProjectData) => CadProjectData, recordUndo = true) => {
      const start = performance.now();
      setProjects((prevList) =>
        prevList.map((proj) => {
          if (proj.id !== activeProjectId) return proj;
          if (recordUndo) {
            setUndoStack((s) => [...s.slice(-19), proj]);
            setRedoStack([]);
          }
          const next = updater(proj);
          scheduleCloudSave(next);
          return next;
        })
      );
      const elapsed = Math.max(0.1, (performance.now() - start + 140) / 1000).toFixed(1);
      setLastBuildTime(`${elapsed} s`);
    },
    [activeProjectId, scheduleCloudSave]
  );

  const handleUndo = () => {
    if (undoStack.length === 0 || !activeProject) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setRedoStack((r) => [...r, activeProject]);
    setProjects((list) => list.map((p) => (p.id === activeProject.id ? prev : p)));
    scheduleCloudSave(prev);
  };

  const handleRedo = () => {
    if (redoStack.length === 0 || !activeProject) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((s) => [...s, activeProject]);
    setProjects((list) => list.map((p) => (p.id === activeProject.id ? next : p)));
    scheduleCloudSave(next);
  };

  const handleManualSave = async () => {
    if (!activeProject || !uid) return;
    if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current);
    setSaveState('saving');
    try {
      if (persistedIdsRef.current.has(activeProject.id)) {
        await updateCloudProject(activeProject, uid);
      } else {
        await createCloudProject(activeProject, uid);
        markProjectPersisted(activeProject.id);
      }
      setSaveState('saved');
      showToast('Saved to cloud workspace');
    } catch {
      setSaveState('error');
      showToast('Could not save project');
    }
  };

  const handleCreateNewProject = async () => {
    if (!uid) return;
    const newId = sanitizeId(`proj_${Date.now()}`, 'proj');
    const newProj = createDefaultBoxProject(uid, newId);
    const count = projects.length + 1;
    newProj.name = `Part ${count}`;
    newProj.kclCode = generateKclCode(newProj.name, newProj.unit, newProj.parameters, newProj.parts);

    setProjects((prev) => [newProj, ...prev]);
    setOpenTabIds((tabs) => [...tabs.filter((t) => t !== newId), newId]);
    setActiveProjectId(newId);
    setSelectedPartId(null);
    setSelectionLabel('No selection');
    try {
      await createCloudProject(newProj, uid);
      markProjectPersisted(newId);
      setSaveState('saved');
    } catch {
      setSaveState('error');
    }
  };

  const handleCloseTab = (tabId: string) => {
    if (openTabIds.length <= 1) return;
    const nextTabs = openTabIds.filter((id) => id !== tabId);
    setOpenTabIds(nextTabs);
    if (activeProjectId === tabId) {
      setActiveProjectId(nextTabs[nextTabs.length - 1]);
    }
  };

  const handleOpenProject = (projId: string) => {
    if (!openTabIds.includes(projId)) {
      setOpenTabIds((tabs) => [...tabs, projId]);
    }
    setActiveProjectId(projId);
    setSelectedPartId(null);
    setSelectionLabel('No selection');
  };

  const handleDeleteProject = async (projId: string) => {
    if (projects.length <= 1) {
      showToast('Keep at least one project open');
      return;
    }
    setProjects((prev) => prev.filter((p) => p.id !== projId));
    const remaining = openTabIds.filter((id) => id !== projId);
    const nextList = projects.filter((p) => p.id !== projId);
    if (remaining.length > 0) {
      setOpenTabIds(remaining);
      if (activeProjectId === projId) setActiveProjectId(remaining[0]);
    } else if (nextList[0]) {
      setOpenTabIds([nextList[0].id]);
      setActiveProjectId(nextList[0].id);
    }
    try {
      await deleteCloudProject(projId);
      showToast('Project deleted');
    } catch {
      showToast('Failed to delete cloud project');
    }
  };

  const handleLoadPreset = (preset: LibraryPreset) => {
    commitProjectChange((proj) => {
      const kcl = generateKclCode(preset.title, preset.unit, preset.parameters, preset.parts);
      return {
        ...proj,
        name: preset.title,
        unit: preset.unit,
        parameters: preset.parameters,
        parts: preset.parts,
        features: buildFeaturesFromParts(preset.parts),
        kclCode: kcl,
      };
    });
    setSelectedPartId(null);
    setSelectionLabel('No selection');
    window.setTimeout(() => viewportRef.current?.fitView(), 80);
    showToast(`Loaded ${preset.title}`);
  };

  const handleParameterChange = (paramName: string, rawValue: number) => {
    if (!Number.isFinite(rawValue)) return;
    commitProjectChange((proj) => {
      const nextParams = proj.parameters.map((p) => {
        if (p.name !== paramName) return p;
        const clamped = Math.max(p.min, Math.min(p.max, rawValue));
        return { ...p, value: Number(clamped.toFixed(3)) };
      });
      const nextParts = syncPartsToPrimaryParameters(proj.parts, nextParams);
      return {
        ...proj,
        parameters: nextParams,
        parts: nextParts,
        kclCode: generateKclCode(proj.name, proj.unit, nextParams, nextParts),
      };
    });
  };

  const handleApplyCode = () => {
    commitProjectChange((proj) => {
      const nextParams = applyParameterEditsFromKcl(codeDraft, proj.parameters);
      const nextParts = syncPartsToPrimaryParameters(proj.parts, nextParams);
      return {
        ...proj,
        parameters: nextParams,
        parts: nextParts,
        kclCode: codeDraft,
      };
    });
    showToast('Script applied to 3D model');
  };

  const handleAddPrimitive = (type: CadPrimitiveType, label: string) => {
    commitProjectChange((proj) => {
      const idx = proj.parts.length + 1;
      const offsetX = idx === 1 ? 0 : ((idx % 2 === 0 ? 1 : -1) * Math.ceil((idx - 1) / 2)) * 5.5;
      const newPart: CadPart = {
        id: sanitizeId(`${type}_${Date.now()}`, type),
        name: `${label.toLowerCase()}_${idx}`,
        type,
        position: [offsetX, type === 'gear' || type === 'flange' ? 1.2 : 3.5, 0],
        rotation: [0, 0, 0],
        dimensions:
          type === 'box' || type === 'roundedBox'
            ? { width: 6, height: 6, depth: 6, bevel: 0.4 }
            : type === 'cylinder'
              ? { radius: 3, height: 7 }
              : type === 'tube'
                ? { radius: 3.5, innerRadius: 2, height: 6 }
                : type === 'gear'
                  ? { radius: 5, innerRadius: 1.5, height: 2, teeth: 14 }
                  : type === 'flange'
                    ? { radius: 5.5, innerRadius: 2.2, height: 1.8, boltHoles: 6, holeRadius: 0.5 }
                    : type === 'bracket'
                      ? { width: 8, height: 7, depth: 5, thickness: 1.1 }
                      : type === 'hex'
                        ? { radius: 3.5, innerRadius: 1.6, height: 3 }
                        : type === 'torus'
                          ? { radius: 3.5, tubeRadius: 0.9 }
                          : { radius: 3.5, height: 6, radiusTop: 0 },
        color: '#bfc3ca',
        metalness: type === 'gear' || type === 'flange' || type === 'hex' ? 0.72 : 0.14,
        roughness: type === 'gear' || type === 'flange' || type === 'hex' ? 0.3 : 0.68,
        visible: true,
      };
      const nextParts = [...proj.parts, newPart].slice(0, 32);
      return {
        ...proj,
        parts: nextParts,
        features: buildFeaturesFromParts(nextParts),
        kclCode: generateKclCode(proj.name, proj.unit, proj.parameters, nextParts),
      };
    });
    showToast(`Added ${label}`);
  };

  const handleTogglePartVisibility = (partId: string) => {
    commitProjectChange((proj) => {
      const nextParts = proj.parts.map((p) =>
        p.id === partId ? { ...p, visible: p.visible === false } : p
      );
      return {
        ...proj,
        parts: nextParts,
        features: buildFeaturesFromParts(nextParts),
      };
    }, false);
  };

  const handleScaleUpHeight = () => {
    commitProjectChange((proj) => {
      const nextParts = proj.parts.map((p) => {
        const nextH = Math.min(40, (p.dimensions.height ?? 6) + 2);
        return {
          ...p,
          dimensions: { ...p.dimensions, height: nextH },
          position: [p.position[0], nextH / 2, p.position[2]] as [number, number, number],
        };
      });
      const nextParams = proj.parameters.map((param) =>
        param.name.toLowerCase() === 'height'
          ? { ...param, value: Math.min(param.max, param.value + 2) }
          : param
      );
      return {
        ...proj,
        parameters: nextParams,
        parts: nextParts,
        kclCode: generateKclCode(proj.name, proj.unit, nextParams, nextParts),
      };
    });
    showToast('Extruded height +2 mm');
  };

  const handleToggleBevel = () => {
    commitProjectChange((proj) => {
      const nextParts = proj.parts.map((p) => {
        if (p.type === 'box') return { ...p, type: 'roundedBox' as const, dimensions: { ...p.dimensions, bevel: 0.6 } };
        if (p.type === 'roundedBox') return { ...p, type: 'box' as const };
        return p;
      });
      return {
        ...proj,
        parts: nextParts,
        kclCode: generateKclCode(proj.name, proj.unit, proj.parameters, nextParts),
      };
    });
    showToast('Toggled edge fillet/bevel');
  };

  const handleDuplicateSelected = () => {
    if (!activeProject) return;
    const target = activeProject.parts.find((p) => p.id === selectedPartId) ?? activeProject.parts[0];
    if (!target) return;
    commitProjectChange((proj) => {
      const copy: CadPart = {
        ...target,
        id: sanitizeId(`${target.type}_${Date.now()}`, 'part'),
        name: `${target.name}_copy`,
        position: [target.position[0] + 6, target.position[1], target.position[2]],
      };
      const nextParts = [...proj.parts, copy].slice(0, 32);
      return {
        ...proj,
        parts: nextParts,
        features: buildFeaturesFromParts(nextParts),
        kclCode: generateKclCode(proj.name, proj.unit, proj.parameters, nextParts),
      };
    });
    showToast('Duplicated solid');
  };

  const handleDeleteSelected = () => {
    if (!activeProject || !selectedPartId || activeProject.parts.length <= 1) return;
    commitProjectChange((proj) => {
      const nextParts = proj.parts.filter((p) => p.id !== selectedPartId);
      return {
        ...proj,
        parts: nextParts,
        features: buildFeaturesFromParts(nextParts),
        kclCode: generateKclCode(proj.name, proj.unit, proj.parameters, nextParts),
      };
    });
    setSelectedPartId(null);
    setSelectionLabel('No selection');
  };

  const handleSnapshot = () => {
    const dataUrl = viewportRef.current?.captureSnapshot();
    if (!dataUrl) return;
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = `${(activeProject?.name || 'gencad').toLowerCase().replace(/\s+/g, '_')}.png`;
    a.click();
    showToast('Viewport snapshot downloaded');
  };

  const handleSendPrompt = async (customText?: string) => {
    const text = (customText ?? promptInput).trim();
    if (!text || generating || !activeProject || !uid) return;

    setChatError(null);
    setPromptInput('');
    const userMsg: ChatMessageData = {
      id: sanitizeId(`msg_u_${Date.now()}`, 'msg'),
      ownerId: uid,
      role: 'user',
      text,
      mode: assistantMode,
      summary: '',
    };
    setMessages((prev) => [...prev, userMsg]);
    if (persistedIdsRef.current.has(activeProject.id)) {
      void saveProjectMessage(activeProject.id, userMsg, uid).catch(() => {});
    } else {
      void createCloudProject(activeProject, uid)
        .then(() => {
          markProjectPersisted(activeProject.id);
          return saveProjectMessage(activeProject.id, userMsg, uid);
        })
        .catch(() => {});
    }

    setGenerating(true);
    const startMs = performance.now();

    try {
      const res = await fetch('/api/cad/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: text,
          mode: assistantMode,
          currentProject: {
            name: activeProject.name,
            unit: activeProject.unit,
            parameters: activeProject.parameters,
            parts: activeProject.parts,
          },
        }),
      });
      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload?.error || `Modeling request failed (${res.status}).`);
      }

      const result = payload?.result ?? {};
      const nextParts = sanitizeParts(result.parts);
      const nextParams = sanitizeParameters(result.parameters, activeProject.unit);
      if (nextParts.length === 0) {
        throw new Error('No 3D parts were returned. Try being more specific about the shape.');
      }

      const nextName = String(result.projectName || activeProject.name).trim().slice(0, 48) || activeProject.name;
      const nextKcl =
        typeof result.kclCode === 'string' && result.kclCode.trim()
          ? result.kclCode
          : generateKclCode(nextName, activeProject.unit, nextParams, nextParts);

      const nextMacro = typeof result.freecadMacroCode === 'string' ? result.freecadMacroCode : '';
      if (nextMacro) setFreecadMacroDraft(nextMacro);

      commitProjectChange((proj) => ({
        ...proj,
        name: nextName,
        parameters: nextParams.length > 0 ? nextParams : proj.parameters,
        parts: nextParts,
        features: buildFeaturesFromParts(nextParts),
        kclCode: nextKcl,
        freecadMacroCode: nextMacro || proj.freecadMacroCode,
      }));

      const elapsed = ((performance.now() - startMs) / 1000).toFixed(1);
      setLastBuildTime(`${elapsed} s`);

      const assistantMsg: ChatMessageData = {
        id: sanitizeId(`msg_a_${Date.now()}`, 'msg'),
        ownerId: uid,
        role: 'assistant',
        text: String(result.reply || `Generated ${nextName} with ${nextParts.length} parametric solid(s).`),
        mode: assistantMode,
        summary: String(result.changeSummary || `${nextParts.length} parts updated`),
      };
      setMessages((prev) => [...prev, assistantMsg]);
      if (persistedIdsRef.current.has(activeProject.id)) {
        void saveProjectMessage(activeProject.id, assistantMsg, uid).catch(() => {});
      }
      window.setTimeout(() => viewportRef.current?.fitView(), 120);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Unable to generate CAD geometry right now.';
      setChatError(msg);
    } finally {
      setGenerating(false);
    }
  };

  if (loadingProjects && !activeProject) {
    return (
      <div className="h-screen w-screen bg-[#111214] text-[#f1f3f5] flex items-center justify-center">
        <div className="flex items-center gap-3 text-sm text-[#a1a6b0]">
          <Loader2 className="w-4 h-4 animate-spin text-[#10b981]" />
          Loading GenCAD.AI workspace...
        </div>
      </div>
    );
  }

  const unitMult = unitFactor(activeProject?.unit ?? 'mm');

  return (
    <div
      className="h-screen w-screen overflow-hidden bg-[#111214] text-[#e6e8ec] flex flex-col select-none"
      onClick={() => {
        setArrangeMenuOpen(false);
        setExportMenuOpen(false);
        setUserMenuOpen(false);
        setActivityMenuOpen(false);
        setModeMenuOpen(false);
        setUnitMenuOpen(false);
      }}
    >
      {/* Top Application Bar matching reference snapshot */}
      <header className="h-10 shrink-0 px-3 flex items-center justify-between border-b border-[#222428] bg-[#111214] gap-3">
        <div className="flex items-center gap-2 min-w-0">
          <button
            type="button"
            onClick={onBackToWebsite}
            className="font-display font-extrabold text-sm tracking-tight text-white px-1.5 hover:text-[#10b981] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            title="Back to GenCAD.AI website"
          >
            GenCAD.AI
          </button>

          <button
            type="button"
            onClick={() => setLibrariesOpen(true)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium text-[#b8bdc7] hover:text-white hover:bg-[#1e2025] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <LayoutGrid className="w-3.5 h-3.5" />
            Libraries
          </button>

          {/* Open project tabs */}
          <div className="flex items-center gap-1 overflow-x-auto max-w-[44vw]">
            {openTabIds.map((tabId) => {
              const tabProj = projects.find((p) => p.id === tabId);
              if (!tabProj) return null;
              const isActive = tabId === activeProject?.id;
              return (
                <div
                  key={tabId}
                  onClick={() => handleOpenProject(tabId)}
                  className={`group flex items-center gap-2 h-7 px-2.5 rounded text-xs border transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                    isActive
                      ? 'bg-[#1c2433] border-[#31415f] text-[#f1f3f5]'
                      : 'bg-transparent border-transparent text-[#9aa0ab] hover:bg-[#1b1d21]'
                  }`}
                >
                  <FileCode2 className="w-3.5 h-3.5 text-[#93c5fd] shrink-0" />
                  <span className="max-w-[120px] truncate">{tabProj.name}</span>
                  <span className="text-[11px] text-[#6f747e] hidden sm:inline">Design</span>
                  {openTabIds.length > 1 && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleCloseTab(tabId);
                      }}
                      className="text-[#6f747e] hover:text-white ml-0.5 cursor-pointer"
                      aria-label={`Close ${tabProj.name}`}
                    >
                      <X className="w-3 h-3" />
                    </button>
                  )}
                </div>
              );
            })}
            <button
              type="button"
              onClick={() => void handleCreateNewProject()}
              className="w-6 h-6 flex items-center justify-center rounded text-[#a1a6b0] hover:text-white hover:bg-[#1e2025] transition-colors shrink-0 cursor-pointer"
              title="New design"
            >
              <Plus className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Right Top Controls */}
        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => setCommandsOpen(true)}
            className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs text-[#b8bdc7] hover:text-white hover:bg-[#1e2025] transition-colors whitespace-nowrap cursor-pointer"
          >
            <Command className="w-3 h-3" />
            <span>Commands</span>
            <span className="text-[10px] text-[#6f747e] font-mono ml-0.5">Ctrl+K</span>
          </button>

          <div className="relative">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setActivityMenuOpen((v) => !v);
                setUserMenuOpen(false);
              }}
              className="hidden md:inline-flex items-center gap-1.5 px-2 py-1 rounded text-xs text-[#b8bdc7] hover:text-white hover:bg-[#1e2025] transition-colors whitespace-nowrap cursor-pointer"
            >
              <Activity className="w-3.5 h-3.5" />
              Activity
              <ChevronDown className="w-3 h-3 text-[#6f747e]" />
            </button>
            {activityMenuOpen && (
              <div
                onClick={(e) => e.stopPropagation()}
                className="absolute right-0 top-8 z-40 w-60 rounded-md border border-[#2f3238] bg-[#1a1c20] p-3 shadow-xl space-y-2 text-xs"
              >
                <div className="font-medium text-[#f1f3f5]">Workspace status</div>
                <div className="flex justify-between text-[#a1a6b0]">
                  <span>Cloud sync</span>
                  <span className="text-[#10b981] font-mono">
                    {saveState === 'saving'
                      ? 'Saving...'
                      : saveState === 'error'
                        ? 'Offline'
                        : 'Synced'}
                  </span>
                </div>
                <div className="flex justify-between text-[#a1a6b0]">
                  <span>Parts in scene</span>
                  <span className="font-mono tabular-nums">{activeProject?.parts.length ?? 0}</span>
                </div>
                <div className="flex justify-between text-[#a1a6b0]">
                  <span>Undo steps</span>
                  <span className="font-mono tabular-nums">{undoStack.length}</span>
                </div>
              </div>
            )}
          </div>

          <div className="hidden lg:inline-flex items-center gap-1.5 px-2 py-1 text-xs text-[#b8bdc7] font-mono tabular-nums">
            <Circle className="w-3.5 h-3.5 text-[#10b981]" />
            {sessionMinutes} min
          </div>

          {/* Google User Avatar Menu */}
          <div className="relative">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setUserMenuOpen((v) => !v);
                setActivityMenuOpen(false);
              }}
              className="w-7 h-7 rounded overflow-hidden border border-[#2f3238] bg-[#23262c] flex items-center justify-center text-xs font-semibold text-[#f1f3f5] cursor-pointer"
              title={user?.email || 'Account'}
            >
              {user?.photoURL ? (
                <img
                  src={user.photoURL}
                  alt={user.displayName || 'User'}
                  referrerPolicy="no-referrer"
                  className="w-full h-full object-cover"
                />
              ) : (
                (user?.displayName?.[0] || user?.email?.[0] || 'G').toUpperCase()
              )}
            </button>
            {userMenuOpen && (
              <div
                onClick={(e) => e.stopPropagation()}
                className="absolute right-0 top-9 z-40 w-56 rounded-md border border-[#2f3238] bg-[#1a1c20] py-1 shadow-xl text-xs"
              >
                <div className="px-3 py-2 border-b border-[#26282e]">
                  <div className="font-medium text-[#f1f3f5] truncate">
                    {user?.displayName || 'CAD Engineer'}
                  </div>
                  <div className="text-[11px] text-[#6f747e] truncate">{user?.email}</div>
                </div>
                <button
                  type="button"
                  onClick={onBackToWebsite}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] flex items-center gap-2 cursor-pointer"
                >
                  <Compass className="w-3.5 h-3.5 text-[#a1a6b0]" />
                  GenCAD.AI Website
                </button>
                <button
                  type="button"
                  onClick={() => void signOutUser()}
                  className="w-full px-3 py-2 text-left text-red-300 hover:bg-[#23262c] flex items-center gap-2 cursor-pointer"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Secondary Sub-toolbar matching screenshot */}
      <div className="h-9 shrink-0 px-3 flex items-center justify-between border-b border-[#222428] bg-[#131417] text-xs">
        <div className="flex items-center gap-3 min-w-0">
          <div className="flex items-center gap-1.5 text-[#e6e8ec] font-mono text-[11px]">
            <FileCode2 className="w-3.5 h-3.5 text-[#818cf8]" />
            <span>{activeProject?.activeFileName ?? 'main.kcl'}</span>
          </div>
          <span className="text-[#6f747e] font-mono tabular-nums text-[11px] flex items-center gap-2">
            <span>&otimes; 0</span>
            <span>&triangle; 0</span>
          </span>
          <span className="text-[#10b981] font-mono tabular-nums text-[11px] flex items-center gap-1">
            <Check className="w-3.5 h-3.5" />
            {lastBuildTime}
          </span>
          <div className="flex items-center gap-1 ml-1">
            <button
              type="button"
              onClick={handleUndo}
              disabled={undoStack.length === 0}
              className="p-1 rounded text-[#a1a6b0] hover:text-white hover:bg-[#202227] disabled:opacity-35 cursor-pointer"
              title="Undo"
            >
              <Undo2 className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={handleRedo}
              disabled={redoStack.length === 0}
              className="p-1 rounded text-[#a1a6b0] hover:text-white hover:bg-[#202227] disabled:opacity-35 cursor-pointer"
              title="Redo"
            >
              <Redo2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => void handleManualSave()}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-[#d4d7de] hover:bg-[#202227] transition-colors cursor-pointer"
          >
            <Save className="w-3.5 h-3.5 text-[#a1a6b0]" />
            <span>{saveState === 'saving' ? 'Saving...' : 'Save'}</span>
          </button>

          <div className="relative">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setExportMenuOpen((v) => !v);
                setArrangeMenuOpen(false);
              }}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-[#d4d7de] hover:bg-[#202227] transition-colors cursor-pointer"
            >
              <Upload className="w-3.5 h-3.5 text-[#a1a6b0]" />
              <span>Export</span>
            </button>
            {exportMenuOpen && (
              <div
                onClick={(e) => e.stopPropagation()}
                className="absolute right-0 top-8 z-40 w-44 rounded-md border border-[#2f3238] bg-[#1a1c20] py-1 shadow-xl text-xs"
              >
                <button
                  type="button"
                  onClick={() => {
                    viewportRef.current?.exportStl(activeProject?.name || 'gencad_part');
                    setExportMenuOpen(false);
                    showToast('Exported STL mesh');
                  }}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] flex items-center gap-2 cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5 text-[#10b981]" />
                  Export .STL Mesh
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (activeProject) {
                      downloadTextFile(activeProject.kclCode, activeProject.activeFileName, 'text/plain');
                      showToast('Exported main.kcl');
                    }
                    setExportMenuOpen(false);
                  }}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] flex items-center gap-2 cursor-pointer"
                >
                  <Code2 className="w-3.5 h-3.5 text-[#93c5fd]" />
                  Export .KCL Script
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const macro = freecadMacroDraft || activeProject?.freecadMacroCode;
                    if (!macro) {
                      showToast('Generate a model first to create a FreeCAD macro');
                    } else {
                      const fileName = `${(activeProject?.name || 'gencad').toLowerCase().replace(/[^a-z0-9]+/gi, '_')}.FCMacro`;
                      downloadTextFile(macro, fileName, 'text/x-python');
                      showToast('Exported FreeCAD macro');
                    }
                    setExportMenuOpen(false);
                  }}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] flex items-center gap-2 cursor-pointer"
                >
                  <Code2 className="w-3.5 h-3.5 text-[#a1a6b0]" />
                  Export .FCMacro
                </button>
                <button
                  type="button"
                  onClick={() => {
                    handleSnapshot();
                    setExportMenuOpen(false);
                  }}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] flex items-center gap-2 cursor-pointer"
                >
                  <Camera className="w-3.5 h-3.5 text-[#a1a6b0]" />
                  Capture .PNG
                </button>
              </div>
            )}
          </div>

          <div className="relative">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setArrangeMenuOpen((v) => !v);
                setExportMenuOpen(false);
              }}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-[#2f3238] bg-[#1b1d22] text-[#e6e8ec] hover:bg-[#23262d] transition-colors cursor-pointer"
            >
              <Layers className="w-3.5 h-3.5 text-[#93c5fd]" />
              <span>Arrange</span>
              <ChevronDown className="w-3 h-3 text-[#6f747e]" />
            </button>
            {arrangeMenuOpen && (
              <div
                onClick={(e) => e.stopPropagation()}
                className="absolute right-0 top-8 z-40 w-48 rounded-md border border-[#2f3238] bg-[#1a1c20] py-1 shadow-xl text-xs"
              >
                <button
                  type="button"
                  onClick={() => {
                    viewportRef.current?.fitView();
                    setArrangeMenuOpen(false);
                  }}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] cursor-pointer"
                >
                  Fit model to viewport
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowGrid((g) => !g);
                    setArrangeMenuOpen(false);
                  }}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] flex justify-between cursor-pointer"
                >
                  <span>Floor grid</span>
                  <span className="text-[#6f747e]">{showGrid ? 'On' : 'Off'}</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const allOn = planes.xz && planes.xy && planes.yz;
                    setPlanes({ xz: !allOn, xy: !allOn, yz: !allOn });
                    setArrangeMenuOpen(false);
                  }}
                  className="w-full px-3 py-2 text-left text-[#d4d7de] hover:bg-[#23262c] flex justify-between cursor-pointer"
                >
                  <span>All datum planes</span>
                  <span className="text-[#6f747e]">
                    {planes.xz || planes.xy || planes.yz ? 'On' : 'Off'}
                  </span>
                </button>
                <div className="my-1 border-t border-[#26282e]" />
                {(['cad', 'metallic', 'wireframe'] as ShadingMode[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => {
                      setShadingMode(m);
                      setArrangeMenuOpen(false);
                    }}
                    className="w-full px-3 py-1.5 text-left text-[#d4d7de] hover:bg-[#23262c] flex justify-between capitalize cursor-pointer"
                  >
                    <span>Shading: {m === 'cad' ? 'CAD Shaded' : m}</span>
                    {shadingMode === m && <Check className="w-3.5 h-3.5 text-[#10b981]" />}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="hidden sm:flex items-center gap-0.5 text-[#6f747e]">
            <button
              type="button"
              onClick={() => viewportRef.current?.setView('front')}
              className="p-1 hover:text-white cursor-pointer"
              title="Front view"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => viewportRef.current?.setView('back')}
              className="p-1 hover:text-white cursor-pointer"
              title="Back view"
            >
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Main 3-Pane CAD Workspace */}
      <div className="flex-1 min-h-0 flex p-1.5 gap-1.5 bg-[#111214]">
        {/* Thin Left Icon Rail */}
        <aside className="w-9 shrink-0 rounded-md flex flex-col items-center py-2 gap-1 bg-[#141518] border border-[#222428]">
          {[
            { id: 'tree' as const, icon: Layers, label: 'Feature Tree' },
            { id: 'code' as const, icon: Code2, label: 'Text Editor' },
            { id: 'files' as const, icon: FolderOpen, label: 'Project Files' },
          ].map((btn) => (
            <button
              key={btn.id}
              type="button"
              onClick={() => {
                setLeftRailTab(btn.id);
                if (btn.id === 'tree') setFeatureTreeOpen(true);
                if (btn.id === 'code') setTextEditorOpen(true);
                if (btn.id === 'files') setProjectFilesOpen(true);
              }}
              className={`w-7 h-7 rounded flex items-center justify-center transition-colors cursor-pointer ${
                leftRailTab === btn.id
                  ? 'bg-[#22262e] text-white'
                  : 'text-[#6f747e] hover:text-[#d4d7de]'
              }`}
              title={btn.label}
            >
              <btn.icon className="w-3.5 h-3.5" />
            </button>
          ))}
        </aside>

        {/* Left Collapsible Panels Stack */}
        <aside className="hidden md:flex w-[268px] shrink-0 flex-col gap-1.5 min-h-0 overflow-y-auto cad-scroll">
          {/* Feature Tree Panel */}
          <div className="rounded-lg border border-[#26282d] bg-[#18191c] overflow-hidden shrink-0">
            <button
              type="button"
              onClick={() => setFeatureTreeOpen((v) => !v)}
              className="w-full h-9 px-3 flex items-center justify-between text-xs font-medium text-[#e6e8ec] hover:bg-[#1e2024] cursor-pointer"
            >
              <span className="flex items-center gap-2">
                <Layers className="w-3.5 h-3.5 text-[#a1a6b0]" />
                Feature Tree
                <ChevronDown
                  className={`w-3 h-3 text-[#6f747e] transition-transform ${
                    featureTreeOpen ? '' : '-rotate-90'
                  }`}
                />
              </span>
            </button>

            {featureTreeOpen && activeProject && (
              <div className="px-2 pb-2.5 space-y-0.5 text-xs">
                {/* Datum Planes matching screenshot */}
                {(
                  [
                    { key: 'xz' as const, label: 'Front plane', axis: 'XZ', color: 'text-[#60a5fa]' },
                    { key: 'xy' as const, label: 'Top plane', axis: 'XY', color: 'text-[#f87171]' },
                    { key: 'yz' as const, label: 'Side plane', axis: 'YZ', color: 'text-[#4ade80]' },
                  ]
                ).map((plane) => (
                  <div
                    key={plane.key}
                    onClick={() => setPlanes((p) => ({ ...p, [plane.key]: !p[plane.key] }))}
                    className="h-7 px-2 rounded flex items-center justify-between hover:bg-[#22242a] cursor-pointer"
                  >
                    <span className="flex items-center gap-2">
                      <Square className="w-3.5 h-3.5 text-[#a1a6b0]" />
                      <span className="text-[#d4d7de]">{plane.label}</span>
                      <span className={`font-mono text-[11px] font-semibold ${plane.color}`}>
                        {plane.axis}
                      </span>
                    </span>
                    <button
                      type="button"
                      className="text-[#6f747e] hover:text-white"
                      aria-label={`Toggle ${plane.label}`}
                    >
                      {planes[plane.key] ? (
                        <Eye className="w-3.5 h-3.5 text-[#d4d7de]" />
                      ) : (
                        <EyeOff className="w-3.5 h-3.5" />
                      )}
                    </button>
                  </div>
                ))}

                <div className="my-2 border-t border-[#26282e]" />

                {/* Editable Parameters */}
                {activeProject.parameters.map((param) => (
                  <div
                    key={param.name}
                    className="h-7 px-2 rounded flex items-center justify-between hover:bg-[#22242a] gap-2"
                  >
                    <span className="flex items-center gap-2 min-w-0">
                      <span className="w-3.5 h-3.5 rounded-[3px] border border-[#6f747e] text-[9px] font-mono flex items-center justify-center text-[#d4d7de] shrink-0">
                        x
                      </span>
                      <span className="text-[#a1a6b0] shrink-0">Parameter</span>
                      <span className="text-[#e6e8ec] truncate">{param.name}</span>
                    </span>

                    {editingParamName === param.name ? (
                      <input
                        type="number"
                        autoFocus
                        step={param.step}
                        min={param.min}
                        max={param.max}
                        defaultValue={(param.value * unitMult).toFixed(3)}
                        onBlur={(e) => {
                          const parsed = Number(e.target.value);
                          if (Number.isFinite(parsed) && parsed > 0) {
                            handleParameterChange(param.name, parsed / unitMult);
                          }
                          setEditingParamName(null);
                        }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') {
                            (e.target as HTMLInputElement).blur();
                          }
                          if (e.key === 'Escape') {
                            setEditingParamName(null);
                          }
                        }}
                        className="w-16 px-1 py-0.5 text-right font-mono text-[11px] tabular-nums bg-[#111214] border border-[#10b981] rounded text-white focus:outline-none"
                      />
                    ) : (
                      <button
                        type="button"
                        onClick={() => setEditingParamName(param.name)}
                        className="font-mono text-[11px] tabular-nums text-[#8e94a0] hover:text-[#10b981] cursor-pointer shrink-0"
                        title="Click to edit dimension"
                      >
                        {(param.value * unitMult).toFixed(3)}
                      </button>
                    )}
                  </div>
                ))}

                {/* Sketch / Region / Solids */}
                <div className="pt-1 space-y-0.5">
                  <div className="h-7 px-2 rounded flex items-center gap-2 text-[#d4d7de] hover:bg-[#22242a]">
                    <ChevronRight className="w-3 h-3 text-[#6f747e]" />
                    <PenTool className="w-3.5 h-3.5 text-[#a1a6b0]" />
                    <span>profile</span>
                  </div>
                  <div className="h-7 pl-7 pr-2 rounded flex items-center gap-2 text-[#d4d7de] hover:bg-[#22242a]">
                    <span className="w-1 h-1 rounded-full bg-[#e6e8ec]" />
                    <span>footprintRegion</span>
                  </div>
                  {activeProject.parts.map((part) => (
                    <div
                      key={part.id}
                      onClick={() => {
                        setSelectedPartId(part.id);
                        setSelectionLabel(`${part.name} (${part.type})`);
                      }}
                      className={`h-7 px-2 rounded flex items-center justify-between cursor-pointer ${
                        selectedPartId === part.id
                          ? 'bg-[#1c2433] text-white'
                          : 'text-[#d4d7de] hover:bg-[#22242a]'
                      }`}
                    >
                      <span className="flex items-center gap-2 min-w-0">
                        <Box className="w-3.5 h-3.5 text-[#a1a6b0] shrink-0" />
                        <span className="truncate">{part.name}</span>
                      </span>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleTogglePartVisibility(part.id);
                        }}
                        className="text-[#6f747e] hover:text-white shrink-0"
                        aria-label={`Toggle ${part.name}`}
                      >
                        {part.visible === false ? (
                          <EyeOff className="w-3 h-3" />
                        ) : (
                          <Eye className="w-3 h-3 opacity-60 hover:opacity-100" />
                        )}
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Named Views Card */}
          <div className="rounded-lg border border-[#26282d] bg-[#18191c] overflow-hidden shrink-0">
            <button
              type="button"
              onClick={() => setNamedViewsOpen((v) => !v)}
              className="w-full h-9 px-3 flex items-center gap-2 text-xs font-medium text-[#e6e8ec] hover:bg-[#1e2024] cursor-pointer"
            >
              <Compass className="w-3.5 h-3.5 text-[#a1a6b0]" />
              Named Views
              <ChevronDown
                className={`w-3 h-3 text-[#6f747e] transition-transform ${
                  namedViewsOpen ? '' : '-rotate-90'
                }`}
              />
            </button>
            {namedViewsOpen && (
              <div className="p-2 pt-0 grid grid-cols-2 gap-1 text-xs">
                {(['isometric', 'front', 'back', 'top', 'bottom', 'left', 'right'] as NamedView[]).map(
                  (view) => (
                    <button
                      key={view}
                      type="button"
                      onClick={() => viewportRef.current?.setView(view)}
                      className="px-2 py-1.5 rounded text-left capitalize text-[#d4d7de] bg-[#202227] hover:bg-[#2a2d35] transition-colors cursor-pointer"
                    >
                      {view}
                    </button>
                  )
                )}
              </div>
            )}
          </div>

          {/* Text Editor Card */}
          <div className="rounded-lg border border-[#26282d] bg-[#18191c] overflow-hidden shrink-0">
            <button
              type="button"
              onClick={() => setTextEditorOpen((v) => !v)}
              className="w-full h-9 px-3 flex items-center justify-between text-xs font-medium text-[#e6e8ec] hover:bg-[#1e2024] cursor-pointer"
            >
              <span className="flex items-center gap-2">
                <Code2 className="w-3.5 h-3.5 text-[#a1a6b0]" />
                Text Editor
                <ChevronDown
                  className={`w-3 h-3 text-[#6f747e] transition-transform ${
                    textEditorOpen ? '' : '-rotate-90'
                  }`}
                />
              </span>
            </button>
            {textEditorOpen && (
              <div className="p-2 pt-0 space-y-2">
                <textarea
                  value={codeDraft}
                  onChange={(e) => setCodeDraft(e.target.value)}
                  spellCheck={false}
                  rows={8}
                  className="w-full rounded border border-[#2a2c31] bg-[#111214] p-2 font-mono text-[11px] leading-5 text-[#d4d7de] focus:outline-none focus:border-[#10b981] resize-y"
                />
                <button
                  type="button"
                  onClick={handleApplyCode}
                  className="w-full py-1.5 rounded text-xs font-medium bg-[#10b981] text-[#051a12] hover:bg-[#0ea572] transition-colors cursor-pointer"
                >
                  Apply script
                </button>
              </div>
            )}
          </div>

          {/* Project Files Card */}
          <div className="rounded-lg border border-[#26282d] bg-[#18191c] overflow-hidden flex-1 flex flex-col min-h-[120px]">
            <button
              type="button"
              onClick={() => setProjectFilesOpen((v) => !v)}
              className="w-full h-9 px-3 flex items-center justify-between text-xs font-medium text-[#e6e8ec] hover:bg-[#1e2024] shrink-0 cursor-pointer"
            >
              <span className="flex items-center gap-2">
                <FolderOpen className="w-3.5 h-3.5 text-[#a1a6b0]" />
                Project Files
                <ChevronDown
                  className={`w-3 h-3 text-[#6f747e] transition-transform ${
                    projectFilesOpen ? '' : '-rotate-90'
                  }`}
                />
              </span>
            </button>
            {projectFilesOpen && (
              <div className="px-2 pb-2 overflow-y-auto cad-scroll space-y-0.5 text-xs">
                <div className="h-7 px-2 rounded flex items-center gap-2 bg-[#1c2433] text-[#f1f3f5] font-mono text-[11px]">
                  <FileCode2 className="w-3.5 h-3.5 text-[#93c5fd] shrink-0" />
                  <span className="truncate">{activeProject?.activeFileName ?? 'main.kcl'}</span>
                </div>
                {projects.length > 1 && (
                  <div className="pt-2 mt-2 border-t border-[#26282e] space-y-0.5">
                    <div className="px-2 pb-1 text-[10px] text-[#6f747e]">Saved projects</div>
                    {projects.map((p) => (
                      <div
                        key={p.id}
                        onClick={() => handleOpenProject(p.id)}
                        className={`group h-7 px-2 rounded flex items-center justify-between cursor-pointer ${
                          p.id === activeProject?.id
                            ? 'text-[#10b981]'
                            : 'text-[#a1a6b0] hover:bg-[#22242a] hover:text-[#f1f3f5]'
                        }`}
                      >
                        <span className="truncate">{p.name}</span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleDeleteProject(p.id);
                          }}
                          className="opacity-0 group-hover:opacity-100 text-[#6f747e] hover:text-red-400 cursor-pointer"
                          title="Delete project"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </aside>

        {/* Center Modeling Viewport Panel */}
        <section className="flex-1 min-w-0 min-h-0 rounded-lg border border-[#26282d] bg-[#161719] flex flex-col overflow-hidden relative">
          {/* Modeling header */}
          <div className="h-9 px-3 border-b border-[#222428] bg-[#18191c] flex items-center justify-between text-xs shrink-0">
            <span className="flex items-center gap-2 font-medium text-[#e6e8ec]">
              <Box className="w-3.5 h-3.5 text-[#a1a6b0]" />
              Modeling
              <span className="text-[#6f747e] font-normal">&middot;</span>
              <span className="text-[#9aa0ab] font-normal truncate max-w-[140px]">
                {activeProject?.name ?? 'Box'}
              </span>
            </span>
            <button
              type="button"
              onClick={() => viewportRef.current?.fitView()}
              className="text-[11px] text-[#8e94a0] hover:text-white inline-flex items-center gap-1 cursor-pointer"
              title="Reset camera"
            >
              <RotateCcw className="w-3 h-3" />
              Fit
            </button>
          </div>

          {/* Floating CAD modeling toolbar strip matching screenshot */}
          <div className="px-2 pt-2 bg-[#161719] flex justify-center shrink-0">
            <div className="inline-flex items-center gap-1 px-2 py-1.5 rounded-lg border border-[#2a2c31] bg-[#1a1c20] overflow-x-auto max-w-full">
              <button
                type="button"
                onClick={() => setPlanes((p) => ({ ...p, xz: !p.xz, xy: !p.xy, yz: p.yz }))}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium text-[#f1f3f5] hover:bg-[#25282f] whitespace-nowrap shrink-0 cursor-pointer"
                title="Toggle sketch datum planes"
              >
                <PenTool className="w-3.5 h-3.5" />
                Start Sketch
              </button>

              <span className="w-px h-4 bg-[#2f3238] mx-1 shrink-0" />

              {[
                { icon: Box, label: 'Add Box', onClick: () => handleAddPrimitive('box', 'Box') },
                { icon: Circle, label: 'Add Cylinder', onClick: () => handleAddPrimitive('cylinder', 'Cylinder') },
                { icon: Cog, label: 'Add Spur Gear', onClick: () => handleAddPrimitive('gear', 'Gear') },
                { icon: DiscIcon, label: 'Add Mounting Flange', onClick: () => handleAddPrimitive('flange', 'Flange') },
                { icon: Hexagon, label: 'Add Hex Nut', onClick: () => handleAddPrimitive('hex', 'Hex') },
                { icon: Square, label: 'Add L-Bracket', onClick: () => handleAddPrimitive('bracket', 'Bracket') },
              ].map((tool) => (
                <button
                  key={tool.label}
                  type="button"
                  onClick={tool.onClick}
                  title={tool.label}
                  className="w-7 h-7 flex items-center justify-center rounded text-[#b8bdc7] hover:text-white hover:bg-[#25282f] shrink-0 transition-colors cursor-pointer"
                >
                  <tool.icon className="w-3.5 h-3.5" />
                </button>
              ))}

              <span className="w-px h-4 bg-[#2f3238] mx-1 shrink-0" />

              <button
                type="button"
                onClick={handleScaleUpHeight}
                title="Extrude height +2 mm"
                className="w-7 h-7 flex items-center justify-center rounded text-[#b8bdc7] hover:text-white hover:bg-[#25282f] shrink-0 cursor-pointer"
              >
                <ArrowUp className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={handleToggleBevel}
                title="Toggle edge bevel/fillet"
                className="w-7 h-7 flex items-center justify-center rounded text-[#b8bdc7] hover:text-white hover:bg-[#25282f] shrink-0 cursor-pointer"
              >
                <Sparkles className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={handleDuplicateSelected}
                title="Duplicate selected part"
                className="w-7 h-7 flex items-center justify-center rounded text-[#b8bdc7] hover:text-white hover:bg-[#25282f] shrink-0 cursor-pointer"
              >
                <Copy className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setShowGrid((g) => !g)}
                title="Toggle floor grid"
                className={`w-7 h-7 flex items-center justify-center rounded shrink-0 cursor-pointer ${
                  showGrid
                    ? 'bg-[#25282f] text-[#10b981]'
                    : 'text-[#b8bdc7] hover:text-white hover:bg-[#25282f]'
                }`}
              >
                <Grid3X3 className="w-3.5 h-3.5" />
              </button>
              {selectedPartId && (activeProject?.parts.length ?? 0) > 1 && (
                <button
                  type="button"
                  onClick={handleDeleteSelected}
                  title="Delete selected part"
                  className="w-7 h-7 flex items-center justify-center rounded text-red-400 hover:bg-red-950/50 shrink-0 cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* 3D WebGL Viewport */}
          <div className="flex-1 min-h-0 relative">
            <CadViewport
              ref={viewportRef}
              parts={activeProject?.parts ?? []}
              planes={planes}
              showGrid={showGrid}
              shadingMode={shadingMode}
              selectedPartId={selectedPartId}
              onSelectPart={(id, label) => {
                setSelectedPartId(id);
                setSelectionLabel(label);
              }}
              isOrthographic={isOrthographic}
            />
          </div>

          {/* Bottom-left viewport status bar matching screenshot */}
          <div className="h-8 px-3 border-t border-[#222428] bg-[#161719] flex items-center justify-between text-[11px] text-[#9aa0ab] shrink-0">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={handleSnapshot}
                className="hover:text-white cursor-pointer"
                title="Capture viewport screenshot"
              >
                <Camera className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setTextEditorOpen((v) => !v)}
                className="hover:text-white cursor-pointer"
                title="Toggle code editor"
              >
                <PenTool className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setIsOrthographic((o) => !o)}
                className={`hover:text-white cursor-pointer ${isOrthographic ? 'text-[#10b981]' : ''}`}
                title="Toggle Orthographic / Perspective projection"
              >
                <Ruler className="w-3.5 h-3.5" />
              </button>

              {/* Unit switcher */}
              <div className="relative">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    setUnitMenuOpen((v) => !v);
                  }}
                  className="inline-flex items-center gap-1 hover:text-white font-mono cursor-pointer"
                >
                  <Minus className="w-3 h-3 rotate-90" />
                  {activeProject?.unit ?? 'mm'}
                </button>
                {unitMenuOpen && (
                  <div
                    onClick={(e) => e.stopPropagation()}
                    className="absolute bottom-6 left-0 z-40 w-20 rounded border border-[#2f3238] bg-[#1a1c20] py-1 shadow-xl"
                  >
                    {(['mm', 'cm', 'in'] as CadUnit[]).map((u) => (
                      <button
                        key={u}
                        type="button"
                        onClick={() => {
                          commitProjectChange((p) => ({
                            ...p,
                            unit: u,
                            kclCode: generateKclCode(p.name, u, p.parameters, p.parts),
                          }));
                          setUnitMenuOpen(false);
                        }}
                        className="w-full px-2.5 py-1 text-left font-mono hover:bg-[#25282f] text-[#d4d7de] cursor-pointer"
                      >
                        {u}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <span className="text-[#4b5059]">|</span>
              <span className="truncate max-w-[200px] text-[#b8bdc7]">{selectionLabel}</span>
            </div>

            <div className="hidden sm:flex items-center gap-2 text-[#6f747e] font-mono tabular-nums">
              <span>{isOrthographic ? 'Ortho' : 'Persp'}</span>
              <span>&middot;</span>
              <span className="capitalize">{shadingMode}</span>
            </div>
          </div>
        </section>

        {/* Right Chats / GenCAD AI Assistant Panel */}
        <aside className="w-[300px] lg:w-[348px] shrink-0 rounded-lg border border-[#26282d] bg-[#18191c] flex flex-col min-h-0 overflow-hidden">
          <div className="h-9 px-3 border-b border-[#222428] flex items-center justify-between text-xs shrink-0">
            <span className="flex items-center gap-2 font-medium text-[#e6e8ec]">
              <MessageSquare className="w-3.5 h-3.5 text-[#a1a6b0]" />
              Chats
            </span>
            {messages.length > 0 && (
              <button
                type="button"
                onClick={() => setMessages([])}
                className="text-[11px] text-[#6f747e] hover:text-[#d4d7de] cursor-pointer"
              >
                Clear
              </button>
            )}
          </div>

          <div className="h-8 px-3 border-b border-[#222428] flex items-center justify-between text-xs shrink-0">
            <span className="inline-flex items-center gap-1.5 text-[#d4d7de] font-medium">
              <Sparkles className="w-3.5 h-3.5 text-[#10b981]" />
              GenCAD AI
            </span>
            <span className="text-[11px] text-[#6f747e]">{assistantMode}</span>
          </div>

          {/* Chat body / empty state */}
          <div ref={chatScrollRef} className="flex-1 min-h-0 overflow-y-auto cad-scroll px-4 py-4">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center px-2 py-4">
                <div className="w-24 h-24 rounded-lg overflow-hidden mb-3 bg-[#141517]">
                  {emblemFailed ? (
                    <div className="w-full h-full flex items-center justify-center border border-[#2a2c31] rounded-lg">
                      <Box className="w-10 h-10 text-[#10b981]" />
                    </div>
                  ) : (
                    <img
                      src="/src/assets/images/gencad_assistant_emblem_1798449210623.jpg"
                      alt="GenCAD AI Assistant"
                      referrerPolicy="no-referrer"
                      onError={() => setEmblemFailed(true)}
                      className="w-full h-full object-cover"
                    />
                  )}
                </div>

                <h2 className="font-display text-lg font-bold text-[#f1f3f5] tracking-tight">
                  Hello, I&apos;m GenCAD.
                </h2>
                <p className="text-xs text-[#a1a6b0] leading-relaxed mt-1 max-w-[230px]">
                  Describe a part and I&apos;ll model it. You can edit it directly in CAD.
                </p>

                {!promoDismissed && (
                  <div className="w-full mt-6 pt-4 border-t border-[#222428] flex items-center justify-between gap-2 text-[11px]">
                    <span className="text-[#a1a6b0] truncate">
                      <span className="text-[#10b981] font-semibold mr-1.5">Library</span>
                      Ready-made gears &amp; flanges
                    </span>
                    <button
                      type="button"
                      onClick={() => setLibrariesOpen(true)}
                      className="text-[#93c5fd] hover:underline shrink-0 cursor-pointer"
                    >
                      Browse
                    </button>
                    <button
                      type="button"
                      onClick={() => setPromoDismissed(true)}
                      className="text-[#6f747e] hover:text-white shrink-0 cursor-pointer"
                      aria-label="Dismiss tip"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </div>
                )}

                <div className="w-full mt-5 space-y-1.5 text-left">
                  <p className="text-[11px] text-[#6f747e] px-1">Try a design prompt:</p>
                  {ASSISTANT_PROMPTS.map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      onClick={() => void handleSendPrompt(sample)}
                      className="w-full px-2.5 py-1.5 rounded text-left text-xs text-[#b8bdc7] hover:text-white hover:bg-[#22242a] transition-colors truncate cursor-pointer"
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {messages.map((m) => (
                  <div
                    key={m.id}
                    className={`rounded-lg px-3 py-2.5 text-xs leading-relaxed ${
                      m.role === 'user'
                        ? 'bg-[#22252b] text-[#f1f3f5] ml-5'
                        : 'bg-[#141518] border border-[#26282e] text-[#d4d7de] mr-2'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{m.text}</p>
                    {m.role === 'assistant' && m.summary && (
                      <div className="mt-2 pt-1.5 border-t border-[#222428] text-[11px] text-[#10b981] font-mono">
                        {m.summary}
                      </div>
                    )}
                  </div>
                ))}
                {generating && (
                  <div className="rounded-lg bg-[#141518] border border-[#26282e] px-3 py-2.5 text-xs text-[#a1a6b0] flex items-center gap-2">
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-[#10b981]" />
                    Building parametric CAD geometry...
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Prompt Composer matching screenshot */}
          <div className="p-2.5 border-t border-[#222428] bg-[#18191c] shrink-0 space-y-2">
            {chatError && (
              <div className="rounded border border-red-500/40 bg-red-950/35 px-2.5 py-2 text-[11px] text-red-200 flex items-start justify-between gap-2">
                <span>{chatError}</span>
                <button
                  type="button"
                  onClick={() => setChatError(null)}
                  className="text-red-300 hover:text-white shrink-0 cursor-pointer"
                >
                  <X className="w-3 h-3" />
                </button>
              </div>
            )}

            <div className="flex items-center gap-1.5 px-1 text-[11px] text-[#a1a6b0]">
              <Lock className="w-3 h-3 text-[#6f747e]" />
              <span className="truncate">{activeProject?.name ?? 'Box'}</span>
            </div>

            <div className="rounded-lg border border-[#32353c] bg-[#1c1e22] focus-within:border-[#4b515c] p-2.5 space-y-2">
              <textarea
                value={promptInput}
                onChange={(e) => setPromptInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void handleSendPrompt();
                  }
                }}
                placeholder="Describe your design..."
                rows={2}
                className="w-full bg-transparent text-xs text-[#f1f3f5] placeholder-[#6f747e] focus:outline-none resize-none leading-relaxed"
              />

              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1 text-[#9aa0ab]">
                  <button
                    type="button"
                    onClick={() => setLibrariesOpen(true)}
                    className="p-1.5 rounded hover:text-white hover:bg-[#272a31] cursor-pointer"
                    title="Attach library preset"
                  >
                    <Paperclip className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={handleSnapshot}
                    className="p-1.5 rounded hover:text-white hover:bg-[#272a31] cursor-pointer"
                    title="Save viewport image"
                  >
                    <Camera className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleLoadPreset(LIBRARY_PRESETS[2])}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] text-[#d4d7de] hover:bg-[#272a31] cursor-pointer"
                    title="Quick load spur gear"
                  >
                    <Cog className="w-3 h-3" />
                    Gear
                  </button>
                </div>

                <div className="flex items-center gap-1.5">
                  <div className="relative">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setModeMenuOpen((v) => !v);
                      }}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] text-[#d4d7de] hover:bg-[#272a31] cursor-pointer"
                    >
                      <Sparkles className="w-3 h-3 text-[#a1a6b0]" />
                      {assistantMode}
                      <ChevronDown className="w-3 h-3 text-[#6f747e]" />
                    </button>
                    {modeMenuOpen && (
                      <div
                        onClick={(e) => e.stopPropagation()}
                        className="absolute bottom-7 right-0 z-40 w-28 rounded border border-[#2f3238] bg-[#1a1c20] py-1 shadow-xl text-xs"
                      >
                        {(['Auto', 'Precise', 'Concept'] as AssistantMode[]).map((m) => (
                          <button
                            key={m}
                            type="button"
                            onClick={() => {
                              setAssistantMode(m);
                              setModeMenuOpen(false);
                            }}
                            className="w-full px-3 py-1.5 text-left text-[#d4d7de] hover:bg-[#25282f] flex justify-between cursor-pointer"
                          >
                            <span>{m}</span>
                            {assistantMode === m && <Check className="w-3 h-3 text-[#10b981]" />}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>

                  <button
                    type="button"
                    disabled={generating || !promptInput.trim()}
                    onClick={() => void handleSendPrompt()}
                    className="w-7 h-7 rounded bg-[#10b981] hover:bg-[#059669] disabled:bg-[#244439] disabled:text-[#6f8f82] text-[#051a12] flex items-center justify-center transition-colors cursor-pointer"
                    aria-label="Send design prompt"
                  >
                    {generating ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <ArrowUp className="w-3.5 h-3.5" />
                    )}
                  </button>
                </div>
              </div>
            </div>

            <p className="text-[10px] text-[#6f747e] text-center leading-tight px-2">
              GenCAD AI can make mistakes. Always verify dimensions before fabrication.
            </p>
          </div>
        </aside>
      </div>

      {/* Transient toast */}
      {toast && (
        <div className="fixed bottom-12 left-1/2 -translate-x-1/2 z-50 px-3.5 py-2 rounded-md border border-[#2f3238] bg-[#1d2026] text-xs text-[#f1f3f5] shadow-xl">
          {toast}
        </div>
      )}

      <CommandPalette
        open={commandsOpen}
        onClose={() => setCommandsOpen(false)}
        onNewProject={() => void handleCreateNewProject()}
        onOpenLibraries={() => setLibrariesOpen(true)}
        onExportStl={() => viewportRef.current?.exportStl(activeProject?.name || 'gencad_part')}
        onExportKcl={() => {
          if (activeProject) {
            downloadTextFile(activeProject.kclCode, activeProject.activeFileName, 'text/plain');
          }
        }}
        onSetView={(v) => viewportRef.current?.setView(v)}
        onTogglePlanes={() =>
          setPlanes((p) => {
            const on = !(p.xz && p.xy && p.yz);
            return { xz: on, xy: on, yz: on };
          })
        }
        onToggleGrid={() => setShowGrid((g) => !g)}
        onResetBox={() => handleLoadPreset(LIBRARY_PRESETS[0])}
      />

      <LibrariesModal
        open={librariesOpen}
        onClose={() => setLibrariesOpen(false)}
        onSelectPreset={handleLoadPreset}
      />
    </div>
  );
}

function DiscIcon({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}
